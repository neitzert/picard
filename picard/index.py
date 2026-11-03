"""Local index — SQLite-backed manifest and chunk-location store.

This is the *only* state PICARD keeps locally.  If the index is lost,
adapters can be scanned (slowly) to rebuild it via ``list_chunks``.
"""

from __future__ import annotations

import atexit
import json
import time
import os
import sqlite3
import tempfile
import threading
import weakref
from pathlib import Path

from picard.manifest import (
    BlockRecord,
    ChunkRecord,
    ChunkStatus,
    Manifest,
)

# PCIX\x01: the whole dump encrypted with a fresh Argon2id key (format v2).
# PCIX\x02: same, but the key is derived once and reused (format v3, block_index 0),
# which is what makes writing the index after every change affordable.
_PCIX_MAGIC = b"PCIX\x01"
_PCIX_MAGIC_V2 = b"PCIX\x02"
# Fresh nonces are random 96-bit values, so retire the key long before collisions matter.
_MAX_FLUSHES_PER_KEY = 1 << 20

_SCHEMA = """\
CREATE TABLE IF NOT EXISTS manifests (
    manifest_id    TEXT PRIMARY KEY,
    path           TEXT NOT NULL,
    original_size  INTEGER NOT NULL,
    block_size     INTEGER NOT NULL,
    total_blocks   INTEGER NOT NULL,
    created_at     TEXT NOT NULL,
    tags           TEXT NOT NULL DEFAULT '{}',
    plaintext_hash TEXT NOT NULL DEFAULT '',
    file_type      TEXT NOT NULL DEFAULT 'regular',
    mode           INTEGER NOT NULL DEFAULT 33188,
    mtime          TEXT NOT NULL DEFAULT '',
    ctime          TEXT NOT NULL DEFAULT '',
    atime          TEXT NOT NULL DEFAULT '',
    uid            INTEGER NOT NULL DEFAULT 0,
    gid            INTEGER NOT NULL DEFAULT 0,
    symlink_target TEXT NOT NULL DEFAULT '',
    nlink          INTEGER NOT NULL DEFAULT 1,
    xattrs         TEXT NOT NULL DEFAULT '{}',
    version        INTEGER NOT NULL DEFAULT 1,
    parent_path    TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS blocks (
    manifest_id  TEXT NOT NULL,
    block_index  INTEGER NOT NULL,
    digest       TEXT NOT NULL,
    size_bytes   INTEGER NOT NULL,
    PRIMARY KEY (manifest_id, block_index),
    FOREIGN KEY (manifest_id) REFERENCES manifests(manifest_id)
);

CREATE TABLE IF NOT EXISTS chunks (
    manifest_id   TEXT NOT NULL,
    block_index   INTEGER NOT NULL,
    chunk_index   INTEGER NOT NULL,
    adapter_name  TEXT NOT NULL,
    location      TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending',
    size_bytes    INTEGER NOT NULL DEFAULT 0,
    digest        TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (manifest_id, block_index, chunk_index),
    FOREIGN KEY (manifest_id, block_index)
        REFERENCES blocks(manifest_id, block_index)
);

-- Chunks that no manifest references any more but that are still on a backend. A delete
-- first removes the manifests and records the orphans here in ONE transaction, then deletes
-- them from the backends and clears each row. Doing it in that order is what makes a delete
-- safe against a concurrent cp/rollback (which cannot reference a chunk whose source is gone),
-- and a backend that is down just leaves rows behind for the next attempt.
CREATE TABLE IF NOT EXISTS pending_deletes (
    adapter_name TEXT NOT NULL,
    location     TEXT NOT NULL,
    queued_at    TEXT NOT NULL,
    PRIMARY KEY (adapter_name, location)
);

-- The salt (and a check value) of the store's master key. The salt must outlive the
-- process: sub-keys are derived from it, so a new random salt per run made every
-- sealed chunk unreadable in the next one.
CREATE TABLE IF NOT EXISTS master_key (
    id     INTEGER PRIMARY KEY CHECK (id = 1),
    salt   BLOB NOT NULL,
    source TEXT NOT NULL,
    check_value BLOB NOT NULL
);

-- Current sealing key version per adapter (see keys.KeyRing.rotate).
CREATE TABLE IF NOT EXISTS key_versions (
    adapter_name TEXT PRIMARY KEY,
    version      INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_manifests_path ON manifests(path);
CREATE INDEX IF NOT EXISTS idx_manifests_parent ON manifests(parent_path);
CREATE INDEX IF NOT EXISTS idx_manifests_path_version ON manifests(path, version);
"""

_MIGRATIONS = [
    "ALTER TABLE manifests ADD COLUMN plaintext_hash TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE chunks ADD COLUMN digest TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE manifests ADD COLUMN file_type TEXT NOT NULL DEFAULT 'regular'",
    "ALTER TABLE manifests ADD COLUMN mode INTEGER NOT NULL DEFAULT 33188",
    "ALTER TABLE manifests ADD COLUMN mtime TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE manifests ADD COLUMN ctime TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE manifests ADD COLUMN atime TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE manifests ADD COLUMN uid INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE manifests ADD COLUMN gid INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE manifests ADD COLUMN symlink_target TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE manifests ADD COLUMN nlink INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE manifests ADD COLUMN xattrs TEXT NOT NULL DEFAULT '{}'",
    "ALTER TABLE manifests ADD COLUMN version INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE manifests ADD COLUMN parent_path TEXT NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS idx_manifests_parent ON manifests(parent_path)",
    "CREATE INDEX IF NOT EXISTS idx_manifests_path_version ON manifests(path, version)",
]


class Index:
    """Thin wrapper around a SQLite database for manifest bookkeeping."""

    def __init__(
        self, db_path: str | Path = ":memory:", *, passphrase: str | None = None,
    ) -> None:
        self._db_path = str(db_path)
        self._passphrase = passphrase
        self._encrypted = False
        self._write_lock = threading.RLock()
        self._flush_lock = threading.Lock()  # keeps snapshots written in order
        self._file_key = None
        self._flushes_on_key = 0
        self._lock_path = None
        # chunk log next to an encrypted index (see wal_append); the cipher is made on first use
        self._wal_f = None
        self._wal_cipher = None
        self._wal_floor: int | None = None  # bytes left by an earlier process end here

        if str(db_path) == ":memory:" or passphrase is None:
            # other processes may write the same file: wait for them instead of failing at 5 s
            self._conn = sqlite3.connect(self._db_path, check_same_thread=False, timeout=30)
        else:
            p = Path(db_path)
            # An encrypted index is a private in-memory copy written back whole: a second
            # process would silently overwrite this one's changes. Refuse instead.
            from picard import filelock
            filelock.acquire(p)
            self._lock_path = p
            try:
                self._open_encrypted(p, passphrase)
            except BaseException:
                # a wrong passphrase must not leave the file locked for the life of the process
                filelock.release(p)
                self._lock_path = None
                raise

        self._conn.row_factory = sqlite3.Row
        if self._db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_SCHEMA)
        for migration in _MIGRATIONS:
            try:
                self._conn.execute(migration)
            except sqlite3.OperationalError:
                pass

        if self._encrypted and self._db_path != ":memory:":
            # An encrypted index lives in memory and reaches disk only through
            # flush(). Write after every change and again at interpreter exit
            # so a command that never calls close() cannot strand its chunks.
            ref = weakref.ref(self)

            def _flush_at_exit(ref=ref) -> None:
                idx = ref()
                if idx is not None:
                    try:
                        idx._autoflush()
                    except Exception:
                        pass

            atexit.register(_flush_at_exit)

    # --- write -------------------------------------------------------------

    def _open_encrypted(self, p: Path, passphrase: str) -> None:
        """Load the encrypted index file into memory (or start an empty one)."""
        if p.exists() and p.stat().st_size > 0:
            raw = p.read_bytes()
            if raw[: len(_PCIX_MAGIC_V2)] == _PCIX_MAGIC_V2:
                from picard.crypto import FileKey, KeyMemo, decrypt
                blob = raw[len(_PCIX_MAGIC_V2) :]
                memo = KeyMemo()
                sql_bytes = decrypt(blob, passphrase, block_index=0, memo=memo)
                # keep the key we just derived: writing back needs no second Argon2id run
                salt = blob[2:18]
                self._file_key = FileKey(salt=salt, cipher=memo.cipher_for(passphrase, salt))
                self._conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._conn.executescript(sql_bytes.decode("utf-8"))
                self._encrypted = True
            elif raw[: len(_PCIX_MAGIC)] == _PCIX_MAGIC:
                from picard.crypto import decrypt
                sql_bytes = decrypt(raw[len(_PCIX_MAGIC) :], passphrase)
                self._conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._conn.executescript(sql_bytes.decode("utf-8"))
                self._encrypted = True
            else:
                self._conn = sqlite3.connect(":memory:", check_same_thread=False)
                file_conn = sqlite3.connect(str(p))
                file_conn.backup(self._conn)
                file_conn.close()
                self._encrypted = True
        else:
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._encrypted = True

    def _begin_immediate(self) -> None:
        """Take SQLite's write lock now.

        Python only opens a transaction at the first INSERT/UPDATE/DELETE, so a SELECT that
        decides what to write (the next version number, whether a chunk is still referenced)
        would run outside it and another process could change the answer in between.
        """
        if not self._conn.in_transaction:
            self._conn.execute("BEGIN IMMEDIATE")

    def _autoflush(self) -> None:
        """Persist an encrypted index after a change (no-op otherwise)."""
        if self._encrypted and self._db_path != ":memory:":
            try:
                self._write_encrypted()
            except sqlite3.ProgrammingError:
                pass  # connection already closed

    def save_manifest(self, m: Manifest, *, assign_version: bool = False) -> None:
        """Insert or replace a full manifest (with blocks and chunks).

        With *assign_version* the manifest gets the next free version of its path, decided inside
        the same transaction as the insert (m.version is updated). Reading the next version
        beforehand and saving later let two writers pick the same one.
        """
        with self._write_lock, self._conn:
            self._save_manifest_raw(m, assign_version=assign_version)
        self._autoflush()

    def save_derived_manifest(self, source_manifest_id: str, new: Manifest, *, assign_version: bool = True) -> None:
        """Save *new*, a copy that shares chunks with an existing manifest.

        The source is checked again inside the transaction: if a concurrent delete removed it (and
        queued its chunks for deletion) between the caller reading it and now, this raises
        LookupError instead of creating a manifest that points at chunks about to disappear.
        """
        with self._write_lock, self._conn:
            self._begin_immediate()
            row = self._conn.execute(
                "SELECT 1 FROM manifests WHERE manifest_id=?", (source_manifest_id,)
            ).fetchone()
            if row is None:
                raise LookupError(f"source manifest {source_manifest_id} no longer exists")
            self._save_manifest_raw(new, assign_version=assign_version)
        self._autoflush()

    @staticmethod
    def _like_prefix(path: str) -> str:
        """LIKE pattern for everything strictly below *path*, with % _ and \\ taken literally."""
        escaped = path.rstrip("/").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return escaped + "/%"

    def pool_locations(self) -> list[tuple[str, str]]:
        """(adapter_name, location) of every chunk a RAID pool placed: locations that are packed
        RaidRefs. Used to tell which member pieces some file still needs."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT DISTINCT adapter_name, location FROM chunks WHERE location LIKE '{\"refs\"%'"
            ).fetchall()
        return [(r["adapter_name"], r["location"]) for r in rows]

    def has_any_manifest(self) -> bool:
        """True if the index references at least one file version (live or deleted)."""
        with self._write_lock:
            return self._conn.execute("SELECT 1 FROM manifests LIMIT 1").fetchone() is not None

    def has_descendants(self, path: str) -> bool:
        """True if any live path lies below *path* (a directory that has no manifest of its own)."""
        with self._write_lock:
            row = self._conn.execute(
                "SELECT 1 FROM manifests m WHERE m.path LIKE ? ESCAPE '\\' AND m.file_type != 'tombstone' "
                "AND m.version = (SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path) LIMIT 1",
                (self._like_prefix(path),),
            ).fetchone()
        return row is not None

    def move_tree(self, src: str, dst: str) -> int:
        """Move *src* and everything below it to *dst*, atomically. Returns manifests moved.

        Each path keeps its whole history, numbered after whatever already lives at its new path
        (those versions are kept, the moved ones become newer). Deleted files under *src* move
        too, so they stay restorable at the new place. One transaction: a crash or a failure
        part-way leaves everything where it was.
        """
        src, dst = src.rstrip("/") or "/", dst.rstrip("/") or "/"

        def parent_of(p: str) -> str:
            head = p.rsplit("/", 1)
            return head[0] if len(head) > 1 and head[0] else "/"

        with self._write_lock, self._conn:
            self._begin_immediate()
            rows = self._conn.execute(
                "SELECT manifest_id, path, version FROM manifests "
                "WHERE path = ? OR path LIKE ? ESCAPE '\\' ORDER BY path, version",
                (src, self._like_prefix(src)),
            ).fetchall()
            if not rows:
                raise LookupError(f"no manifest for path: {src}")
            moving = {r["manifest_id"] for r in rows}
            base_cache: dict[str, int] = {}
            for r in rows:
                new_path = dst + r["path"][len(src):]
                if new_path not in base_cache:
                    others = self._conn.execute(
                        "SELECT manifest_id, version FROM manifests WHERE path = ?", (new_path,)
                    ).fetchall()
                    base_cache[new_path] = max(
                        (o["version"] for o in others if o["manifest_id"] not in moving), default=0,
                    )
                self._conn.execute(
                    "UPDATE manifests SET path=?, parent_path=?, version=? WHERE manifest_id=?",
                    (new_path, parent_of(new_path), base_cache[new_path] + r["version"], r["manifest_id"]),
                )
        self._autoflush()
        return len(rows)

    def move_path(self, src: str, dst: str, dst_parent: str) -> int:
        """Move every version of *src* to *dst*, numbered after dst's newest, atomically.

        Returns how many versions moved. Done in one transaction so a crash cannot leave the
        history split between two paths.
        """
        with self._write_lock, self._conn:
            self._begin_immediate()
            rows = self._conn.execute(
                "SELECT manifest_id, version FROM manifests WHERE path=? ORDER BY version", (src,)
            ).fetchall()
            if not rows:
                raise LookupError(f"no manifest for path: {src}")
            base = self._conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS v FROM manifests WHERE path=?", (dst,)
            ).fetchone()["v"]
            for r in rows:
                self._conn.execute(
                    "UPDATE manifests SET path=?, parent_path=?, version=? WHERE manifest_id=?",
                    (dst, dst_parent, base + r["version"], r["manifest_id"]),
                )
        self._autoflush()
        return len(rows)

    def _save_manifest_raw(self, m: Manifest, *, assign_version: bool = False) -> None:
        """Execute save_manifest SQL without transaction wrapper."""
        if assign_version:
            self._begin_immediate()
            row = self._conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS v FROM manifests WHERE path=?", (m.path,)
            ).fetchone()
            m.version = row["v"] + 1
        self._conn.execute(
            "INSERT OR REPLACE INTO manifests "
            "(manifest_id, path, original_size, block_size, total_blocks, "
            "created_at, tags, plaintext_hash, file_type, mode, mtime, ctime, "
            "atime, uid, gid, symlink_target, nlink, xattrs, version, parent_path) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                m.manifest_id,
                m.path,
                m.original_size,
                m.block_size,
                m.total_blocks,
                m.created_at,
                json.dumps(m.tags),
                m.plaintext_hash,
                m.file_type,
                m.mode,
                m.mtime,
                m.ctime,
                m.atime,
                m.uid,
                m.gid,
                m.symlink_target,
                m.nlink,
                json.dumps(m.xattrs),
                m.version,
                m.parent_path,
            ),
        )
        if m.blocks:
            self._conn.executemany(
                "INSERT OR REPLACE INTO blocks VALUES (?,?,?,?)",
                [
                    (m.manifest_id, b.block_index, b.digest, b.size_bytes)
                    for b in m.blocks
                ],
            )
            chunk_rows = [
                (
                    m.manifest_id,
                    b.block_index,
                    c.chunk_index,
                    c.adapter_name,
                    c.location,
                    c.status.value,
                    c.size_bytes,
                    c.digest,
                )
                for b in m.blocks
                for c in b.chunks
            ]
            if chunk_rows:
                self._conn.executemany(
                    "INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?,?)",
                    chunk_rows,
                )
                # a location that was queued for deletion and is referenced again must not be deleted
                self._conn.executemany(
                    "DELETE FROM pending_deletes WHERE adapter_name=? AND location=?",
                    [(r[3], r[4]) for r in chunk_rows],
                )

    def update_chunk_status(
        self,
        manifest_id: str,
        block_index: int,
        chunk_index: int,
        status: ChunkStatus,
        location: str | None = None,
    ) -> None:
        """Update status (and optionally location) of a single chunk."""
        with self._write_lock, self._conn:
            if location is not None:
                self._conn.execute(
                    "UPDATE chunks SET status=?, location=? "
                    "WHERE manifest_id=? AND block_index=? AND chunk_index=?",
                    (status.value, location, manifest_id, block_index, chunk_index),
                )
            else:
                self._conn.execute(
                    "UPDATE chunks SET status=? "
                    "WHERE manifest_id=? AND block_index=? AND chunk_index=?",
                    (status.value, manifest_id, block_index, chunk_index),
                )
        self._autoflush()

    # --- read --------------------------------------------------------------

    def get_manifest(self, manifest_id: str) -> Manifest | None:
        """Load a full manifest by ID."""
        with self._write_lock:
            row = self._conn.execute(
                "SELECT * FROM manifests WHERE manifest_id=?", (manifest_id,)
            ).fetchone()
            if row is None:
                return None
            return self._row_to_manifest(row)

    def get_manifest_by_path(self, path: str) -> Manifest | None:
        """The live manifest at *path*: its newest version, unless that is a tombstone."""
        m = self.get_latest_manifest(path)
        return None if m is None or m.file_type == "tombstone" else m

    def get_latest_manifest(self, path: str) -> Manifest | None:
        """Newest version of *path*, including a tombstone (a deleted marker)."""
        with self._write_lock:
            row = self._conn.execute(
                "SELECT * FROM manifests WHERE path=? ORDER BY version DESC LIMIT 1",
                (path,),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_manifest(row)

    def get_manifests_by_path(self, path: str) -> list[Manifest]:
        """Every version of *path*, oldest first."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT * FROM manifests WHERE path=? ORDER BY version", (path,)
            ).fetchall()
            return [self._row_to_manifest(r) for r in rows]

    def chunk_locations_in_use(
        self, locations: set[tuple[str, str]], exclude_manifest_ids: set[str],
    ) -> set[tuple[str, str]]:
        """Which of *locations* (adapter_name, location) are still referenced
        by a manifest outside *exclude_manifest_ids*.

        cp and rollback share chunks between manifests, so a chunk may only
        be deleted from its backend when nothing else points at it.
        """
        in_use: set[tuple[str, str]] = set()
        wanted = list(locations)
        excl = list(exclude_manifest_ids)
        with self._write_lock:
            for i in range(0, len(wanted), 300):
                batch = wanted[i : i + 300]
                pairs = ",".join(["(?,?)"] * len(batch))
                params: list[object] = [v for pair in batch for v in pair]
                sql = (
                    "SELECT DISTINCT adapter_name, location FROM chunks "
                    f"WHERE (adapter_name, location) IN ({pairs})"
                )
                if excl:
                    sql += f" AND manifest_id NOT IN ({','.join('?' * len(excl))})"
                    params.extend(excl)
                for r in self._conn.execute(sql, params).fetchall():
                    in_use.add((r["adapter_name"], r["location"]))
        return in_use

    def list_paths(self) -> list[str]:
        """Every live path: the newest version is not a tombstone."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT DISTINCT m.path FROM manifests m "
                "WHERE m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path"
            ).fetchall()
        return [r["path"] for r in rows]

    def list_file_summaries(self) -> list[dict]:
        """Return lightweight summaries for all latest-version files."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT m.manifest_id, m.path, m.original_size, m.block_size, "
                "m.total_blocks, m.created_at, m.file_type "
                "FROM manifests m "
                "WHERE m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path"
            ).fetchall()
            if not rows:
                return []
            mids = [r["manifest_id"] for r in rows]
            placeholders = ",".join("?" * len(mids))
            chunk_rows = self._conn.execute(
                f"SELECT manifest_id, COUNT(*) AS cnt, "
                f"GROUP_CONCAT(DISTINCT adapter_name) AS adapters "
                f"FROM chunks WHERE manifest_id IN ({placeholders}) "
                f"GROUP BY manifest_id",
                mids,
            ).fetchall()
        chunk_map: dict[str, tuple[int, list[str]]] = {}
        for cr in chunk_rows:
            adapters = sorted(cr["adapters"].split(",")) if cr["adapters"] else []
            chunk_map[cr["manifest_id"]] = (cr["cnt"], adapters)
        result = []
        for r in rows:
            mid = r["manifest_id"]
            cnt, adapters = chunk_map.get(mid, (0, []))
            result.append({
                "path": r["path"],
                "manifest_id": mid,
                "original_size": r["original_size"],
                "block_size": r["block_size"],
                "total_blocks": r["total_blocks"],
                "total_chunks": cnt,
                "created_at": r["created_at"],
                "file_type": r["file_type"],
                "adapters": adapters,
            })
        return result

    # --- delete ------------------------------------------------------------

    def delete_manifest(self, manifest_id: str) -> bool:
        """Remove a manifest and its blocks/chunks from the index."""
        with self._write_lock, self._conn:
            self._conn.execute(
                "DELETE FROM chunks WHERE manifest_id=?", (manifest_id,)
            )
            self._conn.execute(
                "DELETE FROM blocks WHERE manifest_id=?", (manifest_id,)
            )
            cur = self._conn.execute(
                "DELETE FROM manifests WHERE manifest_id=?", (manifest_id,)
            )
            deleted = cur.rowcount > 0
        self._autoflush()
        return deleted

    # --- internal ----------------------------------------------------------

    def _row_to_manifest(self, row: sqlite3.Row) -> Manifest:
        mid = row["manifest_id"]
        joined = self._conn.execute(
            "SELECT b.block_index, b.digest, b.size_bytes, "
            "c.chunk_index, c.adapter_name, c.location, c.status, "
            "c.size_bytes AS c_size, c.digest AS c_digest "
            "FROM blocks b LEFT JOIN chunks c "
            "ON b.manifest_id = c.manifest_id AND b.block_index = c.block_index "
            "WHERE b.manifest_id=? ORDER BY b.block_index, c.chunk_index",
            (mid,),
        ).fetchall()
        blocks_map: dict[int, BlockRecord] = {}
        for jr in joined:
            bi = jr["block_index"]
            if bi not in blocks_map:
                blocks_map[bi] = BlockRecord(
                    block_index=bi,
                    digest=jr["digest"],
                    size_bytes=jr["size_bytes"],
                )
            if jr["chunk_index"] is not None:
                blocks_map[bi].chunks.append(
                    ChunkRecord(
                        chunk_index=jr["chunk_index"],
                        adapter_name=jr["adapter_name"],
                        location=jr["location"],
                        status=ChunkStatus(jr["status"]),
                        size_bytes=jr["c_size"],
                        digest=jr["c_digest"],
                    )
                )
        blocks = list(blocks_map.values())
        def _col(name: str, default=""):
            try:
                return row[name]
            except (IndexError, KeyError):
                return default

        return Manifest(
            manifest_id=mid,
            path=row["path"],
            original_size=row["original_size"],
            block_size=row["block_size"],
            total_blocks=row["total_blocks"],
            blocks=blocks,
            created_at=row["created_at"],
            tags=json.loads(row["tags"]),
            plaintext_hash=row["plaintext_hash"],
            file_type=_col("file_type", "regular"),
            mode=_col("mode", 0o100644),
            mtime=_col("mtime", ""),
            ctime=_col("ctime", ""),
            atime=_col("atime", ""),
            uid=_col("uid", 0),
            gid=_col("gid", 0),
            symlink_target=_col("symlink_target", ""),
            nlink=_col("nlink", 1),
            xattrs=json.loads(_col("xattrs", "{}")),
            version=_col("version", 1),
            parent_path=_col("parent_path", ""),
        )

    def list_deleted(self) -> list[dict]:
        """Paths whose newest version is a tombstone, with what could be restored."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT t.path, t.version AS tombstone_version, t.created_at AS deleted_at, "
                "       p.version AS last_version, p.original_size AS last_size "
                "FROM manifests t "
                "LEFT JOIN manifests p ON p.path = t.path AND p.file_type != 'tombstone' "
                "  AND p.version = ("
                "    SELECT MAX(p2.version) FROM manifests p2 "
                "    WHERE p2.path = t.path AND p2.version < t.version AND p2.file_type != 'tombstone') "
                "WHERE t.file_type = 'tombstone' AND t.version = ("
                "  SELECT MAX(t2.version) FROM manifests t2 WHERE t2.path = t.path) "
                "ORDER BY t.path"
            ).fetchall()
        return [
            {
                "path": r["path"],
                "deleted_at": r["deleted_at"],
                "tombstone_version": r["tombstone_version"],
                "last_version": r["last_version"],
                "last_size": r["last_size"] or 0,
            }
            for r in rows
        ]

    def history_stats(self) -> dict[str, int]:
        """Storage held by versions that are not the live newest one.

        Includes everything under a tombstone. This is the space that
        purge() or prune() would give back.
        """
        with self._write_lock:
            row = self._conn.execute(
                "SELECT COUNT(DISTINCT m.manifest_id) AS versions, COUNT(c.chunk_index) AS chunks, "
                "       COALESCE(SUM(c.size_bytes), 0) AS bytes "
                "FROM manifests m LEFT JOIN chunks c ON c.manifest_id = m.manifest_id "
                "WHERE m.file_type != 'tombstone' AND m.version < ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path)"
            ).fetchone()
        return {"versions": row["versions"], "chunk_count": row["chunks"], "bytes": row["bytes"]}

    def list_chunk_refs(
        self, adapter_name: str | None = None, path: str | None = None,
    ) -> list[tuple[str, str]]:
        """Distinct (adapter_name, location) of stored chunks, optionally for one
        adapter and/or one path (every version of it)."""
        sql = "SELECT DISTINCT c.adapter_name, c.location FROM chunks c"
        where: list[str] = []
        params: list[str] = []
        if path is not None:
            sql += " JOIN manifests m ON m.manifest_id = c.manifest_id"
            where.append("m.path = ?")
            params.append(path)
        if adapter_name is not None:
            where.append("c.adapter_name = ?")
            params.append(adapter_name)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY c.adapter_name, c.location"
        with self._write_lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [(r["adapter_name"], r["location"]) for r in rows]

    def replace_chunk_location(
        self, adapter_name: str, old_location: str, new_location: str,
        size_bytes: int, digest: str,
    ) -> int:
        """Point every chunk record at *old_location* to *new_location*.

        Several manifests can share a chunk (cp, rollback), so all of them move
        together. Returns how many records changed. The caller owns the transaction.
        """
        cur = self._conn.execute(
            "UPDATE chunks SET location=?, size_bytes=?, digest=? "
            "WHERE adapter_name=? AND location=?",
            (new_location, size_bytes, digest, adapter_name, old_location),
        )
        return cur.rowcount

    def get_master_key_record(self) -> tuple[bytes, str, bytes] | None:
        """(salt, source, check_value) of the store's master key, or None if not set up yet."""
        with self._write_lock:
            row = self._conn.execute(
                "SELECT salt, source, check_value FROM master_key WHERE id = 1"
            ).fetchone()
        return (bytes(row["salt"]), row["source"], bytes(row["check_value"])) if row else None

    def init_master_key_record(
        self, salt: bytes, source: str, check_value: bytes,
    ) -> tuple[bytes, str, bytes]:
        """Store the master-key record unless one exists; returns what is stored.

        Never overwrites: replacing the salt would orphan everything sealed under it.
        """
        with self._write_lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO master_key (id, salt, source, check_value) VALUES (1,?,?,?)",
                (salt, source, check_value),
            )
        self._autoflush()
        return self.get_master_key_record()

    def remove_manifests(self, manifest_ids) -> list[tuple[str, str]]:
        """Delete manifests and queue the chunks nothing else uses; returns those orphans.

        One transaction: the rows go, the chunks that no remaining manifest references are
        decided and recorded in pending_deletes, and only then does anyone touch a backend. A
        concurrent cp cannot slip in a reference to those chunks, because it needs a source
        manifest that no longer exists (see save_derived_manifest).
        """
        ids = list(dict.fromkeys(manifest_ids))
        if not ids:
            return []
        orphans: list[tuple[str, str]] = []
        with self._write_lock, self._conn:
            self._begin_immediate()
            candidates: set[tuple[str, str]] = set()
            for i in range(0, len(ids), 400):
                batch = ids[i:i + 400]
                marks = ",".join("?" * len(batch))
                for r in self._conn.execute(
                    f"SELECT DISTINCT adapter_name, location FROM chunks WHERE manifest_id IN ({marks})", batch,
                ):
                    candidates.add((r["adapter_name"], r["location"]))
                self._conn.execute(f"DELETE FROM chunks WHERE manifest_id IN ({marks})", batch)
                self._conn.execute(f"DELETE FROM blocks WHERE manifest_id IN ({marks})", batch)
                self._conn.execute(f"DELETE FROM manifests WHERE manifest_id IN ({marks})", batch)
            wanted = list(candidates)
            still_used: set[tuple[str, str]] = set()
            for i in range(0, len(wanted), 300):
                batch = wanted[i:i + 300]
                pairs = ",".join(["(?,?)"] * len(batch))
                params = [v for pair in batch for v in pair]
                for r in self._conn.execute(
                    f"SELECT DISTINCT adapter_name, location FROM chunks WHERE (adapter_name, location) IN ({pairs})", params,
                ):
                    still_used.add((r["adapter_name"], r["location"]))
            orphans = [c for c in wanted if c not in still_used]
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._conn.executemany(
                "INSERT OR IGNORE INTO pending_deletes (adapter_name, location, queued_at) VALUES (?,?,?)",
                [(a, loc, now) for a, loc in orphans],
            )
        self._autoflush()
        return orphans

    def pending_deletes(self) -> list[tuple[str, str]]:
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT adapter_name, location FROM pending_deletes ORDER BY queued_at, adapter_name, location"
            ).fetchall()
        return [(r["adapter_name"], r["location"]) for r in rows]

    def pending_delete_count(self) -> int:
        with self._write_lock:
            return self._conn.execute("SELECT COUNT(*) AS n FROM pending_deletes").fetchone()["n"]

    def queue_deletes(self, items) -> None:
        """Record chunks that must be removed from a backend (used for strays found by recovery)."""
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._write_lock, self._conn:
            self._conn.executemany(
                "INSERT OR IGNORE INTO pending_deletes (adapter_name, location, queued_at) VALUES (?,?,?)",
                [(a, loc, now) for a, loc in items],
            )
        self._autoflush()

    def claim_pending(self, adapter_name: str, location: str) -> bool:
        """True if the chunk may be deleted from its backend now.

        False (and the queue entry is dropped) if some manifest references it again, which can
        happen when an adapter hands back the same location for identical content.
        """
        with self._write_lock, self._conn:
            self._begin_immediate()
            used = self._conn.execute(
                "SELECT 1 FROM chunks WHERE adapter_name=? AND location=? LIMIT 1", (adapter_name, location),
            ).fetchone()
            if used is not None:
                self._conn.execute(
                    "DELETE FROM pending_deletes WHERE adapter_name=? AND location=?", (adapter_name, location),
                )
                return False
        return True

    def finish_pending(self, adapter_name: str, location: str) -> None:
        with self._write_lock, self._conn:
            self._conn.execute(
                "DELETE FROM pending_deletes WHERE adapter_name=? AND location=?", (adapter_name, location),
            )
        self._autoflush()

    def get_chunk_location(self, manifest_id: str, block_index: int, chunk_index: int) -> tuple[str, str] | None:
        """Where the index says a chunk lives now (it moves when reseal rewrites it)."""
        with self._write_lock:
            row = self._conn.execute(
                "SELECT adapter_name, location FROM chunks WHERE manifest_id=? AND block_index=? AND chunk_index=?",
                (manifest_id, block_index, chunk_index),
            ).fetchone()
        return (row["adapter_name"], row["location"]) if row else None

    def get_key_versions(self) -> dict[str, int]:
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT adapter_name, version FROM key_versions"
            ).fetchall()
        return {r["adapter_name"]: r["version"] for r in rows}

    def rotate_key_version(self, adapter_name: str) -> int:
        """Advance and persist the key version for *adapter_name*; returns the new one."""
        with self._write_lock, self._conn:
            row = self._conn.execute(
                "SELECT version FROM key_versions WHERE adapter_name=?", (adapter_name,)
            ).fetchone()
            new = (row["version"] if row else 1) + 1
            self._conn.execute(
                "INSERT OR REPLACE INTO key_versions VALUES (?,?)", (adapter_name, new)
            )
        self._autoflush()
        return new

    def get_next_version(self, path: str) -> int:
        with self._write_lock:
            row = self._conn.execute(
                "SELECT MAX(version) as max_v FROM manifests WHERE path=?", (path,)
            ).fetchone()
            return (row["max_v"] or 0) + 1

    def get_manifest_by_path_version(self, path: str, version: int) -> Manifest | None:
        with self._write_lock:
            row = self._conn.execute(
                "SELECT * FROM manifests WHERE path=? AND version=? LIMIT 1",
                (path, version),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_manifest(row)

    def list_versions(self, path: str) -> list[dict]:
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT manifest_id, version, created_at, original_size, file_type "
                "FROM manifests WHERE path=? ORDER BY version",
                (path,),
            ).fetchall()
        return [
            {
                "manifest_id": r["manifest_id"],
                "version": r["version"],
                "created_at": r["created_at"],
                "original_size": r["original_size"],
                "file_type": r["file_type"],
            }
            for r in rows
        ]

    def list_children(self, parent_path: str) -> list[str]:
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT DISTINCT m.path FROM manifests m "
                "WHERE m.parent_path=? AND m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path",
                (parent_path,),
            ).fetchall()
        return [r["path"] for r in rows]

    def list_children_with_metadata(self, parent_path: str) -> list[dict]:
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT m.path, m.original_size, m.file_type, m.version, "
                "m.mode, m.mtime "
                "FROM manifests m "
                "WHERE m.parent_path = ? AND m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path",
                (parent_path,),
            ).fetchall()
        return [
            {
                "path": r["path"],
                "name": r["path"].rsplit("/", 1)[-1],
                "type": r["file_type"],
                "size": r["original_size"],
                "version": r["version"],
                "mtime": r["mtime"],
                "mode": r["mode"],
            }
            for r in rows
        ]

    def list_children_rich(self, parent_path: str) -> list[dict]:
        """Return children with path, file_type, and original_size (latest version)."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT m.path, m.file_type, m.original_size "
                "FROM manifests m WHERE m.parent_path=? "
                "AND m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path",
                (parent_path,),
            ).fetchall()
        return [
            {"path": r["path"], "file_type": r["file_type"],
             "original_size": r["original_size"]}
            for r in rows
        ]

    def tree_query(self, root: str = "/", max_depth: int = 64) -> list[dict]:
        """Return all descendants of *root* up to *max_depth* via recursive CTE."""
        with self._write_lock:
            rows = self._conn.execute(
                "WITH RECURSIVE descendants(path, file_type, original_size, parent_path, depth) AS ("
                "  SELECT m.path, m.file_type, m.original_size, m.parent_path, 0 "
                "  FROM manifests m WHERE m.parent_path=? "
                "  AND m.file_type != 'tombstone' AND m.version = (SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path) "
                "  UNION ALL "
                "  SELECT m.path, m.file_type, m.original_size, m.parent_path, d.depth + 1 "
                "  FROM manifests m INNER JOIN descendants d ON m.parent_path = d.path "
                "  WHERE d.file_type = 'directory' AND d.depth < ? "
                "  AND m.file_type != 'tombstone' AND m.version = (SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path) "
                ") SELECT path, file_type, original_size, parent_path, depth FROM descendants "
                "ORDER BY path",
                (root, max_depth),
            ).fetchall()
        return [
            {"path": r["path"], "file_type": r["file_type"],
             "original_size": r["original_size"], "parent_path": r["parent_path"],
             "depth": r["depth"]}
            for r in rows
        ]

    def du_stats(self) -> tuple[dict[str, dict[str, int]], int]:
        """Return per-adapter chunk stats and file count via SQL aggregates.

        Returns (adapter_stats, file_count) where adapter_stats maps
        adapter_name -> {"chunk_count": N, "bytes": N}.
        Only counts chunks belonging to each path's latest version.
        """
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT c.adapter_name, COUNT(*) AS cnt, "
                "COALESCE(SUM(c.size_bytes), 0) AS total "
                "FROM chunks c INNER JOIN manifests m "
                "ON c.manifest_id = m.manifest_id "
                "WHERE m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") GROUP BY c.adapter_name"
            ).fetchall()
            fc = self._conn.execute(
                "SELECT COUNT(DISTINCT m.path) AS n FROM manifests m "
                "WHERE m.file_type != 'tombstone' AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path)"
            ).fetchone()
        stats: dict[str, dict[str, int]] = {}
        for r in rows:
            stats[r["adapter_name"]] = {
                "chunk_count": r["cnt"],
                "bytes": r["total"],
            }
        return stats, fc["n"]

    def chunk_stats_for_manifest(self, manifest_id: str) -> tuple[dict[str, int], int]:
        """Return (adapter_distribution, total_chunk_bytes) via SQL aggregate."""
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT adapter_name, COUNT(*) AS cnt, "
                "COALESCE(SUM(size_bytes), 0) AS total "
                "FROM chunks WHERE manifest_id=? GROUP BY adapter_name",
                (manifest_id,),
            ).fetchall()
        dist: dict[str, int] = {}
        total = 0
        for r in rows:
            dist[r["adapter_name"]] = r["cnt"]
            total += r["total"]
        return dist, total

    def list_paths_with_prefix(self, prefix: str) -> list[str]:
        # LIKE treats % and _ as wildcards; escape them so the prefix is literal.
        escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self._write_lock:
            rows = self._conn.execute(
                "SELECT DISTINCT m.path FROM manifests m "
                "WHERE m.path LIKE ? ESCAPE '\\' AND m.file_type != 'tombstone' "
                "AND m.version = ("
                "  SELECT MAX(m2.version) FROM manifests m2 WHERE m2.path = m.path"
                ") ORDER BY m.path",
                (escaped + "%",),
            ).fetchall()
        return [r["path"] for r in rows]

    def update_manifest_metadata(self, manifest_id: str, **fields: object) -> None:
        if not fields:
            return
        allowed = {
            "mode", "mtime", "ctime", "atime", "uid", "gid",
            "nlink", "symlink_target", "xattrs", "tags",
        }
        sets = []
        vals = []
        for k, v in fields.items():
            if k not in allowed:
                continue
            if k in ("xattrs", "tags"):
                v = json.dumps(v)
            sets.append(f"{k}=?")
            vals.append(v)
        if not sets:
            return
        vals.append(manifest_id)
        with self._write_lock, self._conn:
            self._conn.execute(
                f"UPDATE manifests SET {', '.join(sets)} WHERE manifest_id=?",
                vals,
            )
        self._autoflush()

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    @property
    def write_lock(self) -> threading.RLock:
        return self._write_lock

    def flush(self) -> None:
        """Write current database state to disk (encrypted if passphrase set)."""
        if self._db_path == ":memory:" or not self._encrypted:
            return
        self._write_encrypted()

    @property
    def path(self) -> str:
        """The index file (or ':memory:')."""
        return self._db_path

    @property
    def persists_on_flush(self) -> bool:
        """True for an encrypted on-disk index, whose changes only reach disk via flush()."""
        return self._encrypted and self._db_path != ":memory:"

    def _write_encrypted(self) -> None:
        from picard.crypto import encrypt, new_file_key
        # One writer at a time, so an older snapshot can never replace a newer one.
        with self._flush_lock:
            with self._write_lock:
                sql_text = "\n".join(self._conn.iterdump()) + "\n"
                wal_mark = self._wal_size()
            if self._file_key is None or self._flushes_on_key >= _MAX_FLUSHES_PER_KEY:
                self._file_key = new_file_key(self._passphrase)
                self._flushes_on_key = 0
            self._flushes_on_key += 1
            ct = encrypt(
                sql_text.encode("utf-8"), self._passphrase,
                file_key=self._file_key, block_index=0,
            )
            dest = Path(self._db_path)
            fd, tmp = tempfile.mkstemp(dir=str(dest.parent), suffix=".tmp")
            try:
                with open(fd, "wb") as f:
                    f.write(_PCIX_MAGIC_V2 + ct)
                os.replace(tmp, str(dest))
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            # everything logged before the snapshot is in it now; the log keeps only what came later
            self._wal_trim(wal_mark)

    # --- chunk log for an encrypted index ----------------------------------------
    #
    # An encrypted index lives in memory and reaches disk only when flush() runs, so a put that
    # is killed loses the records of the chunks it wrote since the last flush. Each record is
    # therefore also appended to <index>.wal, encrypted under a key derived from the same
    # passphrase, as it is made. A flush trims the part its snapshot already holds. After a
    # kill, recover() reads what is left and restores it into the journal.

    _WAL_MAGIC = b"PCWAL1\n"
    _WAL_HEADER = len(_WAL_MAGIC) + 16

    def _wal_path(self) -> Path | None:
        return Path(self._db_path + ".wal") if self.persists_on_flush else None

    def _wal_size(self) -> int:
        path = self._wal_path()
        if path is None or not path.exists():
            return 0
        if self._wal_f is not None:
            self._wal_f.flush()
        return path.stat().st_size

    def _wal_touch(self) -> None:
        """First contact with the file: whatever is there now was left by an earlier process."""
        if self._wal_floor is None:
            path = self._wal_path()
            self._wal_floor = path.stat().st_size if path is not None and path.exists() else 0

    def _wal_ready(self, create: bool) -> bool:
        """Open the log for appending (creating it if *create*); False if there is none."""
        from picard.crypto import KeyMemo
        path = self._wal_path()
        if path is None:
            return False
        self._wal_touch()
        if path.exists() and path.stat().st_size >= self._WAL_HEADER:
            if self._wal_cipher is None:
                head = path.read_bytes()[: self._WAL_HEADER]
                if head[: len(self._WAL_MAGIC)] != self._WAL_MAGIC:
                    raise ValueError(f"{path} is not a PICARD chunk log")
                self._wal_cipher = KeyMemo().cipher_for(self._passphrase, head[len(self._WAL_MAGIC):])
        elif create:
            salt = os.urandom(16)
            self._wal_cipher = KeyMemo().cipher_for(self._passphrase, salt)
            path.write_bytes(self._WAL_MAGIC + salt)
            self._wal_floor = self._WAL_HEADER
        else:
            return False
        if self._wal_f is None and create:
            self._wal_f = open(path, "ab")
        return True

    def wal_append(self, journal_id: str, adapter_name: str, location: str) -> None:
        """Log that *journal_id* wrote this chunk. A no-op unless the index is encrypted on disk."""
        if not self.persists_on_flush:
            return
        import json
        with self._write_lock:
            self._wal_ready(create=True)
            nonce = os.urandom(12)
            ct = self._wal_cipher.encrypt(
                nonce, json.dumps([journal_id, adapter_name, location]).encode(), b"picard-wal",
            )
            self._wal_f.write(len(nonce + ct).to_bytes(4, "big") + nonce + ct)
            self._wal_f.flush()  # to the OS: survives the process being killed

    def wal_read(self) -> list[tuple[str, str, str]]:
        """Every (journal_id, adapter_name, location) in the log, including earlier processes'."""
        import json
        with self._write_lock:
            if not self._wal_ready(create=False):
                return []
            if self._wal_f is not None:
                self._wal_f.flush()
            data = self._wal_path().read_bytes()
        out: list[tuple[str, str, str]] = []
        pos = self._WAL_HEADER
        while pos + 4 <= len(data):
            n = int.from_bytes(data[pos : pos + 4], "big")
            if n < 13 or pos + 4 + n > len(data):
                break  # torn last record from the kill
            blob = data[pos + 4 : pos + 4 + n]
            pos += 4 + n
            try:
                rec = json.loads(self._wal_cipher.decrypt(blob[:12], blob[12:], b"picard-wal"))
            except Exception:
                continue
            out.append((rec[0], rec[1], rec[2]))
        return out

    def _wal_rewrite(self, keep: bytes) -> None:
        path = self._wal_path()
        if self._wal_f is not None:
            self._wal_f.close()
            self._wal_f = None
        if len(keep) <= self._WAL_HEADER:
            path.unlink(missing_ok=True)
            self._wal_cipher = None
            self._wal_floor = None
            return
        tmp = path.with_suffix(".wal.tmp")
        tmp.write_bytes(keep)
        os.replace(tmp, path)

    def _wal_trim(self, mark: int) -> None:
        """Drop the part of this process's log that a snapshot taken at *mark* already holds."""
        path = self._wal_path()
        if path is None:
            return
        with self._write_lock:
            if not path.exists():
                return
            self._wal_touch()
            if self._wal_f is not None:
                self._wal_f.flush()
            data = path.read_bytes()
            floor = self._wal_floor or self._WAL_HEADER
            if mark <= floor:
                return
            self._wal_rewrite(data[:floor] + data[mark:])

    def wal_consume(self) -> None:
        """Forget what an earlier process left (the caller has restored it). Later records stay."""
        path = self._wal_path()
        if path is None:
            return
        with self._write_lock:
            if not path.exists():
                return
            self._wal_touch()
            if self._wal_f is not None:
                self._wal_f.flush()
            data = path.read_bytes()
            floor = self._wal_floor or self._WAL_HEADER
            self._wal_rewrite(data[: self._WAL_HEADER] + data[floor:])
            if path.exists():
                self._wal_floor = self._WAL_HEADER

    def close(self) -> None:
        try:
            if self._encrypted and self._db_path != ":memory:":
                self._write_encrypted()
        finally:
            if self._wal_f is not None:
                self._wal_f.close()
                self._wal_f = None
            self._conn.close()
            if self._lock_path is not None:
                from picard import filelock
                filelock.release(self._lock_path)
                self._lock_path = None
