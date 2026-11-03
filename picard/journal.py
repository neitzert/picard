"""Write-ahead journal for crash recovery during put operations.

The journal table lives in the same SQLite database as the Index,
sharing its connection for transactional atomicity.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class JournalState(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMMITTED = "committed"
    ROLLED_BACK = "rolled_back"


@dataclass(slots=True)
class JournalEntry:
    journal_id: str
    operation: str
    path: str
    manifest_id: str
    state: JournalState
    created_at: str
    metadata: dict
    owner_pid: int | None = None


_JOURNAL_SCHEMA = """\
CREATE TABLE IF NOT EXISTS journal_entries (
    journal_id  TEXT PRIMARY KEY,
    operation   TEXT NOT NULL,
    path        TEXT NOT NULL,
    manifest_id TEXT,
    state       TEXT NOT NULL DEFAULT 'pending',
    created_at  TEXT NOT NULL,
    metadata    TEXT NOT NULL DEFAULT '{}',
    owner_pid   INTEGER,
    updated_at  TEXT
);

-- Every chunk a put has written, recorded as it lands. The manifest is only
-- saved when the put commits, so after a crash this table is the only record
-- of which chunks on the backends belong to nothing.
CREATE TABLE IF NOT EXISTS journal_chunks (
    journal_id   TEXT NOT NULL,
    adapter_name TEXT NOT NULL,
    location     TEXT NOT NULL,
    PRIMARY KEY (journal_id, adapter_name, location)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Journal:
    """WAL backed by a SQLite table."""

    def __init__(
        self, conn: sqlite3.Connection, *, write_lock: threading.Lock | None = None,
    ) -> None:
        self._conn = conn
        self._conn.row_factory = sqlite3.Row
        self._lock = write_lock or threading.Lock()
        self._conn.executescript(_JOURNAL_SCHEMA)
        for column in ("owner_pid INTEGER", "updated_at TEXT"):  # journals made before these existed
            try:
                self._conn.execute(f"ALTER TABLE journal_entries ADD COLUMN {column}")
            except sqlite3.OperationalError:
                pass

    def begin(self, operation: str, path: str, manifest_id: str) -> str:
        jid = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO journal_entries "
                "(journal_id, operation, path, manifest_id, state, created_at, metadata, owner_pid, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (jid, operation, path, manifest_id, JournalState.PENDING.value, now, "{}", os.getpid(), now),
            )
        return jid

    def mark_in_progress(self, journal_id: str, metadata: dict | None = None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE journal_entries SET state=?, metadata=?, updated_at=? WHERE journal_id=?",
                (JournalState.IN_PROGRESS.value, json.dumps(metadata or {}), _now(), journal_id),
            )

    def update_metadata(self, journal_id: str, metadata: dict) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE journal_entries SET metadata=? WHERE journal_id=?",
                (json.dumps(metadata), journal_id),
            )

    def record_chunk(self, journal_id: str, adapter_name: str, location: str) -> None:
        """Note that an operation wrote this chunk (so a crash can clean it up)."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO journal_chunks VALUES (?,?,?)",
                (journal_id, adapter_name, location),
            )
            self._conn.execute(
                "UPDATE journal_entries SET updated_at=? WHERE journal_id=?", (_now(), journal_id),
            )

    def restore_chunks(self, records: list[tuple[str, str, str]]) -> int:
        """Re-add chunk records read back from the chunk log of an encrypted index.

        Only operations still open are restored; the others finished and need nothing.
        Returns how many rows were added. Does not touch updated_at: this is not activity.
        """
        open_ids = {e.journal_id for e in self.get_incomplete()}
        rows = [r for r in records if r[0] in open_ids]
        if not rows:
            return 0
        with self._lock, self._conn:
            before = self._conn.total_changes
            self._conn.executemany("INSERT OR IGNORE INTO journal_chunks VALUES (?,?,?)", rows)
            return self._conn.total_changes - before

    def get_chunks(self, journal_id: str) -> list[tuple[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT adapter_name, location FROM journal_chunks WHERE journal_id=?",
                (journal_id,),
            ).fetchall()
        return [(r["adapter_name"], r["location"]) for r in rows]

    def forget_chunks(self, journal_id: str, chunks: list[tuple[str, str]]) -> None:
        """Drop rows for chunks that have been deleted from their backend."""
        with self._lock, self._conn:
            self._conn.executemany(
                "DELETE FROM journal_chunks "
                "WHERE journal_id=? AND adapter_name=? AND location=?",
                [(journal_id, a, loc) for a, loc in chunks],
            )

    def commit(self, journal_id: str) -> None:
        with self._lock, self._conn:
            self._commit_raw(journal_id)

    def _commit_raw(self, journal_id: str) -> None:
        """Execute commit SQL without transaction wrapper."""
        self._conn.execute(
            "UPDATE journal_entries SET state=? WHERE journal_id=?",
            (JournalState.COMMITTED.value, journal_id),
        )
        # The manifest now owns these chunks.
        self._conn.execute("DELETE FROM journal_chunks WHERE journal_id=?", (journal_id,))

    def rollback(self, journal_id: str, *, keep_chunks: bool = False) -> None:
        """Mark an operation rolled back.

        Its chunk records are dropped too, unless *keep_chunks* (recovery uses
        that when some chunks could not be deleted yet).
        """
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE journal_entries SET state=? WHERE journal_id=?",
                (JournalState.ROLLED_BACK.value, journal_id),
            )
            if not keep_chunks:
                self._conn.execute(
                    "DELETE FROM journal_chunks WHERE journal_id=?", (journal_id,)
                )

    def get_incomplete(self) -> list[JournalEntry]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM journal_entries WHERE state IN (?, ?) ORDER BY created_at",
                (JournalState.PENDING.value, JournalState.IN_PROGRESS.value),
            ).fetchall()
        return [
            JournalEntry(
                journal_id=r["journal_id"],
                operation=r["operation"],
                path=r["path"],
                manifest_id=r["manifest_id"],
                state=JournalState(r["state"]),
                created_at=r["created_at"],
                metadata=json.loads(r["metadata"]),
                owner_pid=r["owner_pid"],
            )
            for r in rows
        ]

    def cleanup_committed(self, max_age_hours: int = 0) -> int:
        """Remove completed journal entries older than *max_age_hours*.

        Default of 0 cleans up all committed/rolled-back entries immediately.
        Pass a positive value to retain recent entries for auditing.
        """
        if max_age_hours <= 0:
            with self._lock, self._conn:
                cur = self._conn.execute(
                    "DELETE FROM journal_entries WHERE state IN (?, ?)",
                    (JournalState.COMMITTED.value, JournalState.ROLLED_BACK.value),
                )
                self._conn.execute(
                    "DELETE FROM journal_chunks WHERE journal_id NOT IN "
                    "(SELECT journal_id FROM journal_entries)"
                )
                return cur.rowcount
        from datetime import timedelta
        cutoff = (
            datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        ).isoformat()
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM journal_entries WHERE state IN (?, ?) "
                "AND created_at < ?",
                (
                    JournalState.COMMITTED.value,
                    JournalState.ROLLED_BACK.value,
                    cutoff,
                ),
            )
            return cur.rowcount
