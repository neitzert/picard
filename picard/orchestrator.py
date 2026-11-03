"""Orchestrator — the flock's shared instinct.

Coordinates encryption, chunking, scattering across adapters,
and the reverse path: gathering, verifying, reassembling, decrypting.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import hmac
import logging
import math
import os
import time
import uuid
from datetime import datetime, timezone
from collections.abc import AsyncIterator
from typing import Sequence

from picard.adapters.base import Adapter, StoredChunkRef
from picard.cache import BlockCache
from picard.config import VALID_RM_MODES
from picard.chunker import Chunk, chunkify, reassemble
from picard.crypto import KeyMemo, decrypt, encrypt, new_file_key
from picard.envelope import MAX_ENVELOPE_OVERHEAD, envelope_key_version, seal, unseal
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, SealedStoreError, derive_correlation_tag
from picard.proc import pid_alive
from picard.manifest import (
    BlockRecord,
    ChunkRecord,
    ChunkStatus,
    Manifest,
    block_digest,
)

# Default block size — how much plaintext goes into one encrypted block.
DEFAULT_BLOCK_SIZE = 64 * 1024  # 64 KiB


class _WriteCtx:
    """Per-put state: the file key is derived once, when the first block needs it."""

    __slots__ = ("file_key", "lock", "jid", "last_flush", "flushing")

    def __init__(self) -> None:
        self.file_key = None
        self.lock = asyncio.Lock()
        self.jid: str | None = None  # journal entry to log written chunks under
        self.last_flush = 0.0
        self.flushing = False


# Blocks at or above this size are encrypted off the event loop.
_INLINE_CRYPTO_LIMIT = 1 << 20

# At most this many Argon2id derivations (64 MiB each) run at once.
_KDF_CONCURRENCY = 2

# While a put runs against an encrypted index, its journal is only in memory until the
# index is written. Write it at most this often (seconds) so a hard kill loses little.
_JOURNAL_FLUSH_INTERVAL = 1.0


class Orchestrator:
    """High-level API: put / get / ls / rm over an adapter set + index."""

    def __init__(
        self,
        adapters: Sequence[Adapter],
        index: Index,
        *,
        block_size: int = DEFAULT_BLOCK_SIZE,
        key_ring: KeyRing | None = None,
        block_cache: BlockCache | None = None,
        journal: Journal | None = None,
        adapter_timeout: float = 30.0,
        per_file_kdf: bool = True,
        rm_mode: str = "purge",
    ) -> None:
        if not adapters:
            raise ValueError("need at least one adapter")
        self._adapters = list(adapters)
        self._adapter_map: dict[str, Adapter] = {
            a.profile().name: a for a in self._adapters
        }
        self._index = index
        self._block_size = block_size
        self._key_ring = key_ring
        self._block_cache = block_cache
        self._journal = journal
        self._next_adapter: int = 0
        self._adapter_timeout = adapter_timeout
        # True: one Argon2id derivation per file, v3 blocks. False: the older
        # format with a fresh derivation for every block (v2). Both are always
        # readable; this only chooses what new writes use.
        self._per_file_kdf = per_file_kdf
        if rm_mode not in VALID_RM_MODES:
            raise ValueError(f"rm_mode must be one of {sorted(VALID_RM_MODES)}, got {rm_mode!r}")
        self._rm_mode = rm_mode
        self._refresh_key_versions()
        self._kdf_sem_state: tuple[object, asyncio.Semaphore] | None = None
        # journal entries of operations running in THIS process; recover() never touches them
        self._active_jids: set[str] = set()

    async def _journal_checkpoint(self, ctx: _WriteCtx | None, *, force: bool = False) -> None:
        """Make the journal durable if it lives in an encrypted (in-memory) index.

        A plain on-disk index commits every journal write itself, so this does nothing
        there. Otherwise write the index, at most once per _JOURNAL_FLUSH_INTERVAL.
        """
        if ctx is None or self._journal is None or not self._index.persists_on_flush:
            return
        if not force and (ctx.flushing or time.monotonic() - ctx.last_flush < _JOURNAL_FLUSH_INTERVAL):
            return
        ctx.flushing = True
        try:
            await asyncio.to_thread(self._index.flush)
        finally:
            ctx.flushing = False
            ctx.last_flush = time.monotonic()

    def _refresh_key_versions(self) -> None:
        """Pick up key versions rotated by another process."""
        if self._key_ring is not None:
            self._key_ring.versions.update(self._index.get_key_versions())

    def rotate_key(self, adapter_name: str) -> int:
        """Seal new chunks for *adapter_name* under a fresh sub-key.

        Chunks already stored keep working: each sealed chunk records the
        key version it used. The new version is saved in the index.
        Returns the new version.
        """
        if self._key_ring is None:
            raise ValueError("no key ring: sealed chunks are not in use")
        if adapter_name not in self._adapter_map:
            raise LookupError(f"no adapter named {adapter_name!r}")
        new = self._index.rotate_key_version(adapter_name)
        self._key_ring.versions[adapter_name] = new
        return new

    async def reseal(
        self, *, adapter: str | None = None, path: str | None = None,
        dry_run: bool = False, concurrency: int = 8,
    ) -> dict:
        """Re-seal stored chunks under the current sub-key of their adapter.

        rotate_key() only changes what NEW chunks use; this brings the old ones along, so a
        sub-key you no longer trust protects nothing. For each chunk sealed under an older
        key: the new chunk is written first, the index is switched to it in one transaction
        (every manifest sharing the chunk moves together), and only then is the old chunk
        deleted. The data blocks themselves are not touched, so nothing needs the passphrase
        beyond the key ring. A crash leaves the old chunk in place; recover() removes a new
        one that was never switched to. Run it when no other writes are in flight.

        *adapter* and *path* narrow the scan; *dry_run* only counts.
        Returns scanned / resealed / already_current / unsealed (never sealed) / vanished (deleted
        meanwhile) / failed / left_behind (old chunks that could not be deleted) and the first errors.
        """
        if self._key_ring is None:
            raise ValueError("no key ring: chunks are not sealed")
        if adapter is not None and adapter not in self._adapter_map:
            raise LookupError(f"no adapter named {adapter!r}")
        self._refresh_key_versions()
        refs = self._index.list_chunk_refs(adapter_name=adapter, path=path)
        report: dict = {
            "scanned": len(refs), "resealed": 0, "already_current": 0, "unsealed": 0, "vanished": 0,
            "failed": 0, "left_behind": 0, "errors": [],
        }
        sem = asyncio.Semaphore(max(1, concurrency))

        async def one(adapter_name: str, location: str) -> None:
            async with sem:
                try:
                    outcome = await self._reseal_chunk(adapter_name, location, dry_run)
                except Exception as exc:
                    report["failed"] += 1
                    if len(report["errors"]) < 20:
                        report["errors"].append(f"{adapter_name} {location}: {exc}")
                    return
            if outcome == "current":
                report["already_current"] += 1
            elif outcome == "plain":
                report["unsealed"] += 1  # never sealed: nothing to bring up to date
            elif outcome == "gone":
                report["vanished"] += 1  # deleted by someone else while we scanned
            else:
                report["resealed"] += 1
                if outcome == "resealed_leftover":
                    report["left_behind"] += 1

        await asyncio.gather(*(one(a, loc) for a, loc in refs))
        return report

    async def _reseal_chunk(self, adapter_name: str, location: str, dry_run: bool) -> str:
        adapter = self._adapter_by_name(adapter_name)
        old_ref = StoredChunkRef(adapter_name=adapter_name, location=location)
        try:
            wire = await asyncio.wait_for(adapter.read_chunk(old_ref), timeout=self._adapter_timeout)
        except Exception:
            # deleted while we were looking: nothing references it any more, so nothing to re-seal.
            # A chunk the index still points at that cannot be read is a real failure.
            if not self._index.chunk_locations_in_use({(adapter_name, location)}, set()):
                return "gone"
            raise
        if wire.startswith("PCHK:"):
            return "plain"
        if envelope_key_version(bytes.fromhex(wire)) == self._key_ring.current_version(adapter_name):
            return "current"
        if dry_run:
            return "resealed"

        encoded = self._unseal_wire(adapter_name, wire)
        original_manifest_id = Chunk.decode(encoded).manifest_id  # what the tag was derived from
        new_wire = seal(
            encoded, self._key_ring.current_sub_key(adapter_name), original_manifest_id,
        ).hex()
        digest = hashlib.sha256(new_wire.encode()).hexdigest()

        jid = None
        if self._journal is not None:
            # A synthetic manifest id: recover() must never find a real manifest for this entry
            jid = self._journal.begin("reseal", location, f"reseal-{uuid.uuid4().hex}")
            self._active_jids.add(jid)
        new_ref = None
        try:
            new_ref = await asyncio.wait_for(
                adapter.write_chunk(new_wire), timeout=self._adapter_timeout,
            )
            if jid:
                self._journal.record_chunk(jid, new_ref.adapter_name, new_ref.location)
                self._index.wal_append(jid, new_ref.adapter_name, new_ref.location)
            with self._index.write_lock, self._index.connection:
                moved = self._index.replace_chunk_location(
                    adapter_name, location, new_ref.location, len(new_wire), digest,
                )
                if jid:
                    self._journal._commit_raw(jid)
            self._index.flush()
            if moved == 0:  # nothing references the old chunk any more (deleted meanwhile)
                await adapter.delete_chunk(new_ref)
                return "current"
        except (Exception, asyncio.CancelledError):
            # The index still points at the old chunk, which is untouched; drop the new one.
            if new_ref is not None:
                try:
                    await adapter.delete_chunk(new_ref)
                except Exception:
                    pass
            if jid and self._journal is not None:
                self._journal.rollback(jid)
            raise
        finally:
            if jid:
                self._active_jids.discard(jid)
        try:
            await asyncio.wait_for(adapter.delete_chunk(old_ref), timeout=self._adapter_timeout)
        except Exception:
            return "resealed_leftover"
        return "resealed"

    def _decode_wire(self, adapter_name: str, wire_str: str) -> str:
        """The PCHK string inside whatever a backend stored.

        Sealing is a property of each chunk, not of the whole store: the CLI seals everything it
        writes, but chunks stored before the store was sealed, or by an entry point that had no
        passphrase, are plain PCHK strings. Both can sit side by side.
        """
        if wire_str.startswith("PCHK:"):
            return wire_str
        if self._key_ring is None:
            raise SealedStoreError(
                "this chunk is sealed and no key is available; give the passphrase "
                "(`picard keyring set`, or PICARD_PASSPHRASE)"
            )
        return self._unseal_wire(adapter_name, wire_str)

    def _unseal_wire(self, adapter_name: str, wire_str: str) -> str:
        envelope = bytes.fromhex(wire_str)
        sub_key = self._key_ring.get_sub_key(adapter_name, envelope_key_version(envelope))
        return unseal(envelope, sub_key)

    def configure(
        self, *, block_size: int | None = None, per_file_kdf: bool | None = None,
        rm_mode: str | None = None,
    ) -> None:
        """Change settings of a running orchestrator; they apply to later operations."""
        if block_size is not None:
            if not isinstance(block_size, int) or block_size < 1:
                raise ValueError(f"block_size must be a positive integer, got {block_size!r}")
            self._block_size = block_size
        if per_file_kdf is not None:
            self._per_file_kdf = bool(per_file_kdf)
        if rm_mode is not None:
            if rm_mode not in VALID_RM_MODES:
                raise ValueError(f"rm_mode must be one of {sorted(VALID_RM_MODES)}, got {rm_mode!r}")
            self._rm_mode = rm_mode

    @property
    def rm_mode(self) -> str:
        """What rm() does by default: "purge" or "tombstone"."""
        return self._rm_mode

    def set_per_file_kdf(self, enabled: bool) -> None:
        """Choose the format for files written from now on."""
        self._per_file_kdf = bool(enabled)

    def _kdf_slot(self) -> asyncio.Semaphore:
        """Semaphore limiting concurrent Argon2id runs, bound to the running loop."""
        loop = asyncio.get_running_loop()
        if self._kdf_sem_state is None or self._kdf_sem_state[0] is not loop:
            self._kdf_sem_state = (loop, asyncio.Semaphore(_KDF_CONCURRENCY))
        return self._kdf_sem_state[1]

    async def close(self) -> None:
        """Close all adapters and release resources."""
        await asyncio.gather(
            *(a.close() for a in self._adapters), return_exceptions=True,
        )
        if self._block_cache is not None:
            self._block_cache.clear()
        self._index.flush()

    # --- public API --------------------------------------------------------

    async def put(
        self,
        path: str,
        data: bytes,
        passphrase: str,
        *,
        mode: int = 0o100644,
    ) -> Manifest:
        """Encrypt, chunk, scatter *data* and return its manifest."""
        self._refresh_key_versions()
        total_blocks = math.ceil(len(data) / self._block_size) if data else 0
        now = datetime.now(timezone.utc).isoformat()
        parent = self._parent_of(path)
        manifest = Manifest(
            path=path,
            original_size=len(data),
            block_size=self._block_size,
            total_blocks=total_blocks,
            created_at=now,
            plaintext_hash=hashlib.sha256(data).hexdigest(),
            mtime=now,
            ctime=now,
            atime=now,
            mode=mode,
            version=0,  # assigned inside the transaction that saves it
            parent_path=parent,
        )

        jid = None
        write_ctx = _WriteCtx()
        if self._journal:
            jid = self._journal.begin("put", path, manifest.manifest_id)
            write_ctx.jid = jid
            self._active_jids.add(jid)
            # The entry must exist on disk before any chunk is written: recover() finds
            # chunks by the manifest id it records, even ones that were never logged.
            await self._journal_checkpoint(write_ctx, force=True)
        try:
            if self._journal and jid:
                for bi in range(total_blocks):
                    start = bi * self._block_size
                    end = start + self._block_size
                    plaintext_block = data[start:end]
                    await self._scatter_block(manifest, bi, plaintext_block, passphrase, write_ctx)
                    self._journal.mark_in_progress(jid, {"last_block": bi})
            elif total_blocks > 1:
                sem = asyncio.Semaphore(8)
                async def _guarded_scatter(bi: int) -> None:
                    start = bi * self._block_size
                    end = start + self._block_size
                    async with sem:
                        await self._scatter_block(
                            manifest, bi, data[start:end], passphrase, write_ctx,
                        )
                results = await asyncio.gather(
                    *(_guarded_scatter(bi) for bi in range(total_blocks)),
                    return_exceptions=True,
                )
                manifest.blocks.sort(key=lambda b: b.block_index)
                errors = [r for r in results if isinstance(r, BaseException)]
                if errors:
                    raise errors[0]
            else:
                for bi in range(total_blocks):
                    start = bi * self._block_size
                    end = start + self._block_size
                    await self._scatter_block(manifest, bi, data[start:end], passphrase, write_ctx)

            if self._journal and jid:
                with self._index.write_lock, self._index.connection:
                    self._index._save_manifest_raw(manifest, assign_version=True)
                    self._journal._commit_raw(jid)
                self._index.flush()
            else:
                self._index.save_manifest(manifest, assign_version=True)
        except (Exception, asyncio.CancelledError):
            await self._abort_put(manifest, jid)
            raise
        finally:
            if jid:
                self._active_jids.discard(jid)
        return manifest

    async def get(
        self, path: str, passphrase: str, *, follow_symlinks: bool = True,
    ) -> bytes:
        """Retrieve and decrypt the file at *path*."""
        manifest = self._resolve_path(path, follow_symlinks)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")
        if manifest.file_type != "regular":
            raise FileNotFoundError(f"not a regular file: {path}")
        blocks = sorted(manifest.blocks, key=lambda b: b.block_index)
        memo = KeyMemo()
        if len(blocks) <= 1:
            parts = [await self._decrypt_block(manifest, b, passphrase, memo) for b in blocks]
        else:
            parts = list(await asyncio.gather(
                *(self._decrypt_block(manifest, b, passphrase, memo) for b in blocks)
            ))
        data = b"".join(parts)
        self._check_integrity(manifest, len(blocks), data)
        return data

    async def get_block(
        self, path: str, block_index: int, passphrase: str,
    ) -> bytes:
        """Fetch, reassemble, and decrypt a single block of *path*."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")
        for block in manifest.blocks:
            if block.block_index == block_index:
                return await self._decrypt_block(manifest, block, passphrase, KeyMemo())
        raise IndexError(
            f"block {block_index} not found (file has {manifest.total_blocks} blocks)"
        )

    async def read_range(
        self, path: str, offset: int, length: int, passphrase: str,
    ) -> bytes:
        """Read *length* bytes starting at *offset* within *path*."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")
        if offset >= manifest.original_size:
            return b""
        end = min(offset + length, manifest.original_size)
        bs = manifest.block_size
        start_bi = offset // bs
        end_bi = (end - 1) // bs

        blocks_by_idx = {b.block_index: b for b in manifest.blocks}
        needed = list(range(start_bi, end_bi + 1))
        memo = KeyMemo()
        for bi in needed:
            if bi not in blocks_by_idx:
                raise ValueError(f"missing block {bi}")

        if len(needed) <= 1:
            decrypted = [await self._decrypt_block(
                manifest, blocks_by_idx[needed[0]], passphrase, memo
            )] if needed else []
        else:
            decrypted = list(await asyncio.gather(*(
                self._decrypt_block(manifest, blocks_by_idx[bi], passphrase, memo)
                for bi in needed
            )))

        result: list[bytes] = []
        for i, bi in enumerate(needed):
            pt = decrypted[i]
            blk_start = bi * bs
            lo = max(offset, blk_start) - blk_start
            hi = min(end, blk_start + bs) - blk_start
            result.append(pt[lo:hi])
        return b"".join(result)

    async def put_stream(
        self,
        path: str,
        stream: AsyncIterator[bytes],
        passphrase: str,
        *,
        size_hint: int = 0,
        mode: int = 0o100644,
    ) -> Manifest:
        """Encrypt and scatter data from an async iterator, one block at a time."""
        self._refresh_key_versions()
        now = datetime.now(timezone.utc).isoformat()
        parent = self._parent_of(path)

        manifest = Manifest(
            path=path,
            original_size=0,
            block_size=self._block_size,
            total_blocks=0,
            created_at=now,
            mtime=now, ctime=now, atime=now,
            mode=mode,
            version=0,  # assigned inside the transaction that saves it
            parent_path=parent,
        )

        jid = None
        write_ctx = _WriteCtx()
        if self._journal:
            jid = self._journal.begin("put", path, manifest.manifest_id)
            write_ctx.jid = jid
            self._active_jids.add(jid)
            # The entry must exist on disk before any chunk is written: recover() finds
            # chunks by the manifest id it records, even ones that were never logged.
            await self._journal_checkpoint(write_ctx, force=True)

        try:
            hasher = hashlib.sha256()
            buffer = bytearray()
            buf_offset = 0
            bi = 0
            total_size = 0

            async for chunk_data in stream:
                buffer.extend(chunk_data)
                while len(buffer) - buf_offset >= self._block_size:
                    plaintext_block = bytes(
                        buffer[buf_offset : buf_offset + self._block_size]
                    )
                    buf_offset += self._block_size
                    hasher.update(plaintext_block)
                    total_size += len(plaintext_block)
                    await self._scatter_block(manifest, bi, plaintext_block, passphrase, write_ctx)
                    bi += 1
                    if self._journal and jid:
                        self._journal.mark_in_progress(
                            jid, {"last_block": bi - 1}
                        )

            if buf_offset > 0:
                buffer = bytearray(buffer[buf_offset:])
                buf_offset = 0
            if buffer:
                plaintext_block = bytes(buffer)
                hasher.update(plaintext_block)
                total_size += len(plaintext_block)
                await self._scatter_block(manifest, bi, plaintext_block, passphrase, write_ctx)
                bi += 1
                if self._journal and jid:
                    self._journal.mark_in_progress(
                        jid, {"last_block": bi - 1}
                    )

            manifest.original_size = total_size
            manifest.total_blocks = bi
            manifest.plaintext_hash = hasher.hexdigest()

            if self._journal and jid:
                with self._index.write_lock, self._index.connection:
                    self._index._save_manifest_raw(manifest, assign_version=True)
                    self._journal._commit_raw(jid)
                self._index.flush()
            else:
                self._index.save_manifest(manifest, assign_version=True)

        except (Exception, asyncio.CancelledError):
            await self._abort_put(manifest, jid)
            raise
        finally:
            if jid:
                self._active_jids.discard(jid)

        return manifest

    async def get_stream(
        self, path: str, passphrase: str, *, follow_symlinks: bool = True,
    ) -> AsyncIterator[bytes]:
        """Yield decrypted blocks one at a time with 1-block lookahead."""
        manifest = self._resolve_path(path, follow_symlinks)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")
        if manifest.file_type != "regular":
            raise FileNotFoundError(f"not a regular file: {path}")
        blocks = sorted(manifest.blocks, key=lambda b: b.block_index)
        if not blocks:
            return
        if len(blocks) != manifest.total_blocks:
            raise ValueError(
                f"{manifest.path}: index holds {len(blocks)} of "
                f"{manifest.total_blocks} blocks, refusing partial read"
            )
        hasher = hashlib.sha256()
        memo = KeyMemo()
        pending: asyncio.Task | None = asyncio.ensure_future(
            self._decrypt_block(manifest, blocks[0], passphrase, memo)
        )
        for i, block in enumerate(blocks):
            current = await pending
            if i + 1 < len(blocks):
                pending = asyncio.ensure_future(
                    self._decrypt_block(manifest, blocks[i + 1], passphrase, memo)
                )
            else:
                pending = None
            hasher.update(current)
            yield current
        if manifest.plaintext_hash and not hmac.compare_digest(
            hasher.hexdigest(), manifest.plaintext_hash
        ):
            raise ValueError(f"{manifest.path}: plaintext hash mismatch")

    async def ls(self, path: str = "") -> list[str]:
        """List virtual paths. With *path*, list children of that directory."""
        if path:
            return self._index.list_children(path)
        return self._index.list_paths()

    async def find(self, prefix: str) -> list[str]:
        """Find paths matching a prefix."""
        return self._index.list_paths_with_prefix(prefix)

    async def rm(
        self, path: str, *, mode: str | None = None, all_versions: bool = True,
    ) -> bool:
        """Delete a file. What that means depends on *mode* (default: the rm_mode setting).

        ``purge``: every version goes, and so do its chunks, except chunks another
        manifest still references (cp and rollback share them). Nothing is left to restore.

        ``tombstone``: a deletion marker becomes the newest version. The file vanishes from
        listings and reads, but its versions and chunks stay, so undelete() brings it back
        and get_version() still reads old content. purge() or prune() frees the space.
        Directories and symlinks hold no data and are always purged.

        *all_versions* only matters for purge: False drops just the newest version.
        """
        mode = mode or self._rm_mode
        if mode not in VALID_RM_MODES:
            raise ValueError(f"mode must be one of {sorted(VALID_RM_MODES)}, got {mode!r}")
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            return False
        if manifest.file_type == "directory":
            children = self._index.list_children(path)
            if children:
                raise OSError(f"directory not empty: {path}")

        if mode == "tombstone" and manifest.file_type == "regular":
            now = datetime.now(timezone.utc).isoformat()
            self._index.save_manifest(Manifest(
                path=path, original_size=0, block_size=0, total_blocks=0, created_at=now,
                file_type="tombstone", mode=manifest.mode, mtime=now, ctime=now, atime=now,
                version=0, parent_path=manifest.parent_path,
                tags={"deleted": manifest.manifest_id},
            ), assign_version=True)
            return True

        doomed = self._index.get_manifests_by_path(path) if all_versions else [manifest]
        await self._delete_manifests(doomed, path)
        return True

    async def purge(self, path: str) -> bool:
        """Permanently delete a path: every version, deletion markers, and the chunks only it used.

        Works on files that rm(mode="tombstone") already hid. Returns False if there is nothing.
        """
        versions = self._index.get_manifests_by_path(path)
        if not versions:
            return False
        if versions[-1].file_type == "directory" and self._index.list_children(path):
            raise OSError(f"directory not empty: {path}")
        await self._delete_manifests(versions, path)
        return True

    async def undelete(self, path: str) -> Manifest:
        """Bring back a file hidden by rm(mode="tombstone"); returns the restored version."""
        latest = self._index.get_latest_manifest(path)
        if latest is None:
            raise FileNotFoundError(f"no history for path: {path}")
        if latest.file_type != "tombstone":
            raise FileExistsError(f"not deleted: {path}")
        earlier = [m for m in self._index.get_manifests_by_path(path)
                   if m.file_type != "tombstone" and m.version < latest.version]
        if not earlier:
            raise FileNotFoundError(f"nothing left to restore for {path} (history was purged)")
        self._index.delete_manifest(latest.manifest_id)
        return self._index.get_manifest_by_path(path)

    async def prune(self, path: str, keep: int) -> dict:
        """Keep only the newest *keep* versions of *path* and free the rest.

        A deletion marker counts as a version. The newest version is never removed.
        """
        if keep < 1:
            raise ValueError("keep must be at least 1")
        versions = self._index.get_manifests_by_path(path)
        doomed = versions[:-keep] if len(versions) > keep else []
        if not doomed:
            return {"removed_versions": 0, "freed_chunks": 0, "pending_chunks": 0}
        freed, pending = await self._delete_manifests(doomed, path)
        return {"removed_versions": len(doomed), "freed_chunks": freed, "pending_chunks": pending}

    async def deleted(self) -> list[dict]:
        """Files hidden by a deletion marker: path, when, and which version would return."""
        return self._index.list_deleted()

    async def _delete_manifests(self, doomed: list[Manifest], label: str) -> tuple[int, int]:
        """Remove manifests and free the chunks nothing else references.

        Returns (chunks deleted, chunks still waiting). The manifests are gone as soon as this
        returns; chunks a backend would not delete stay queued (pending_deletes) and are retried
        by recover(). That order is what lets a delete run next to cp, rollback, reseal and other
        writers without ever removing a chunk that something still points at.
        """
        orphans = self._index.remove_manifests([m.manifest_id for m in doomed])
        done, failed = await self._drain_pending(orphans)
        if failed:
            logging.getLogger(__name__).warning(
                "delete %s: %d chunk(s) could not be deleted yet and are queued for retry", label, failed,
            )
        return done, failed

    async def _drain_pending(self, items=None, *, concurrency: int = 8) -> tuple[int, int]:
        """Delete queued orphan chunks from their backends. Returns (deleted, failed)."""
        todo = list(items) if items is not None else self._index.pending_deletes()
        done = failed = 0
        sem = asyncio.Semaphore(max(1, concurrency))

        async def one(adapter_name: str, location: str) -> None:
            nonlocal done, failed
            async with sem:
                if not self._index.claim_pending(adapter_name, location):
                    return  # something references it again: leave it alone
                try:
                    adapter = self._adapter_by_name(adapter_name)
                    await asyncio.wait_for(
                        adapter.delete_chunk(StoredChunkRef(adapter_name=adapter_name, location=location)),
                        timeout=self._adapter_timeout,
                    )
                except Exception:
                    failed += 1
                    return
                self._index.finish_pending(adapter_name, location)
                done += 1

        await asyncio.gather(*(one(a, loc) for a, loc in todo))
        return done, failed

    def pending_deletes(self) -> int:
        """Chunks removed from the index whose backend delete has not succeeded yet."""
        return self._index.pending_delete_count()

    async def info(self, path: str) -> dict:
        """Return detailed metadata about a stored file."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")

        adapter_distribution, total_chunk_bytes = (
            self._index.chunk_stats_for_manifest(manifest.manifest_id)
        )

        return {
            "path": manifest.path,
            "manifest_id": manifest.manifest_id,
            "original_size": manifest.original_size,
            "block_size": manifest.block_size,
            "total_blocks": manifest.total_blocks,
            "total_chunks": manifest.total_chunks,
            "total_chunk_bytes": total_chunk_bytes,
            "created_at": manifest.created_at,
            "plaintext_hash": manifest.plaintext_hash,
            "adapter_distribution": adapter_distribution,
            "tags": manifest.tags,
            "all_stored": manifest.all_stored,
        }

    async def verify(self, path: str) -> dict:
        """Verify integrity of all chunks for a file."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")

        report: dict = {
            "path": manifest.path,
            "manifest_id": manifest.manifest_id,
            "total_blocks": manifest.total_blocks,
            "total_chunks": manifest.total_chunks,
            "verified_chunks": 0,
            "missing_chunks": 0,
            "corrupt_blocks": 0,
            "errors": [],
        }

        async def _verify_block(block: BlockRecord) -> dict:
            block_report: dict = {
                "verified": 0, "missing": 0, "corrupt": False, "errors": [],
            }

            async def _read_cr(cr):
                wire_str, adapter_name = await self._read_chunk_following_moves(manifest, block.block_index, cr)
                encoded = self._decode_wire(adapter_name, wire_str)
                return cr, Chunk.decode(encoded)

            results = await asyncio.gather(
                *(_read_cr(cr) for cr in block.chunks),
                return_exceptions=True,
            )
            raw_chunks: list[Chunk] = []
            block_ok = True
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    cr = block.chunks[i]
                    block_report["missing"] += 1
                    block_report["errors"].append({
                        "block_index": block.block_index,
                        "chunk_index": cr.chunk_index,
                        "adapter": cr.adapter_name,
                        "error": str(result),
                    })
                    block_ok = False
                else:
                    _, chunk = result
                    raw_chunks.append(chunk)
                    block_report["verified"] += 1

            if block_ok and raw_chunks:
                try:
                    ct = reassemble(
                        raw_chunks, expected_total=len(block.chunks),
                        expected_block=block.block_index,
                    )
                except ValueError as exc:
                    block_report["corrupt"] = True
                    block_report["errors"].append({
                        "block_index": block.block_index,
                        "error": f"cannot reassemble: {exc}",
                    })
                    return block_report
                if not hmac.compare_digest(block_digest(ct), block.digest):
                    block_report["corrupt"] = True
                    block_report["errors"].append({
                        "block_index": block.block_index,
                        "error": "block digest mismatch",
                    })
            return block_report

        blocks = sorted(manifest.blocks, key=lambda b: b.block_index)
        block_reports = await asyncio.gather(
            *(_verify_block(b) for b in blocks)
        )
        for br in block_reports:
            report["verified_chunks"] += br["verified"]
            report["missing_chunks"] += br["missing"]
            if br["corrupt"]:
                report["corrupt_blocks"] += 1
            report["errors"].extend(br["errors"])

        report["ok"] = (
            report["missing_chunks"] == 0 and report["corrupt_blocks"] == 0
        )
        return report

    async def cp(self, src_path: str, dst_path: str) -> bool:
        """Copy a virtual file to a new path (re-indexes, no re-scatter).

        The copy shares chunks with the source; rm keeps shared chunks alive.
        """
        manifest = self._index.get_manifest_by_path(src_path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {src_path}")
        new_manifest = copy.deepcopy(manifest)
        new_manifest.manifest_id = uuid.uuid4().hex
        new_manifest.path = dst_path
        new_manifest.parent_path = self._parent_of(dst_path)
        new_manifest.created_at = datetime.now(timezone.utc).isoformat()
        try:
            # checks the source still exists in the same transaction as the insert
            self._index.save_derived_manifest(manifest.manifest_id, new_manifest)
        except LookupError:
            raise FileNotFoundError(f"{src_path} was deleted while it was being copied") from None
        return True

    async def mv(self, src_path: str, dst_path: str) -> bool:
        """Rename a path, moving its whole version history.

        A directory moves with everything below it, in one transaction (a directory that exists
        only because files live under it counts). The rules follow rename(2): a directory cannot
        move into itself, onto a file, or onto a directory that has contents; a file cannot
        replace a directory. Anything else at *dst_path* is replaced: the moved versions are
        numbered after what was there, so they win, and the old ones stay in the history.
        """
        src = src_path.rstrip("/") or "/"
        dst = dst_path.rstrip("/") or "/"
        if src == dst:
            return True
        if src == "/":
            raise OSError("cannot move the root directory")
        manifest = self._index.get_manifest_by_path(src)
        implicit_dir = manifest is None and self._index.has_descendants(src)
        if manifest is None and not implicit_dir:
            raise FileNotFoundError(f"no manifest for path: {src_path}")
        is_dir = implicit_dir or manifest.file_type == "directory"

        if is_dir and dst.startswith(src + "/"):
            raise OSError(f"cannot move a directory into itself: {src_path} -> {dst_path}")
        target = self._index.get_manifest_by_path(dst)
        if is_dir:
            if target is not None and target.file_type != "directory":
                raise NotADirectoryError(f"not a directory: {dst_path}")
            if self._index.list_children(dst):
                raise OSError(f"directory not empty: {dst_path}")
        elif target is not None and target.file_type == "directory":
            raise IsADirectoryError(f"is a directory: {dst_path}")

        try:
            if is_dir:
                self._index.move_tree(src, dst)
            else:
                self._index.move_path(src, dst, self._parent_of(dst))
        except LookupError:
            raise FileNotFoundError(f"no manifest for path: {src_path}") from None
        return True

    async def du(self) -> dict:
        """Storage usage summary per adapter."""
        adapter_stats, total_files = self._index.du_stats()
        total_bytes = sum(s["bytes"] for s in adapter_stats.values())
        total_chunks = sum(s["chunk_count"] for s in adapter_stats.values())

        relevant = [
            a for a in self._adapters if a.profile().name in adapter_stats
        ]
        if relevant:
            async def _cap(a):
                return a.profile().name, await a.capacity()
            results = await asyncio.gather(
                *(_cap(a) for a in relevant), return_exceptions=True,
            )
            for result in results:
                if not isinstance(result, Exception):
                    name, cap = result
                    adapter_stats[name]["capacity"] = cap

        return {
            "total_bytes": total_bytes,
            "total_chunks": total_chunks,
            "total_files": total_files,
            "adapters": adapter_stats,
            # older versions and everything behind deletion markers: what purge/prune frees
            "history": self._index.history_stats(),
            "pending_deletes": self._index.pending_delete_count(),
        }

    # --- directories -------------------------------------------------------

    async def mkdir(
        self, path: str, *, mode: int = 0o040755, parents: bool = False,
    ) -> Manifest:
        """Create a directory entry."""
        if parents:
            self._ensure_parents(path)
        now = datetime.now(timezone.utc).isoformat()
        parent = self._parent_of(path)
        manifest = Manifest(
            path=path,
            original_size=0,
            block_size=0,
            total_blocks=0,
            created_at=now,
            file_type="directory",
            mode=mode,
            mtime=now,
            ctime=now,
            atime=now,
            version=0,
            parent_path=parent,
        )
        self._index.save_manifest(manifest, assign_version=True)
        return manifest

    async def rmdir(self, path: str) -> bool:
        """Remove an empty directory."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            return False
        if manifest.file_type != "directory":
            raise OSError(f"not a directory: {path}")
        children = self._index.list_children(path)
        if children:
            raise OSError(f"directory not empty: {path}")
        self._index.delete_manifest(manifest.manifest_id)
        return True

    async def tree(self, path: str = "/", *, max_depth: int = 64) -> dict:
        """Return a nested dict representing the directory tree."""
        flat = self._index.tree_query(path, max_depth)
        nodes: dict[str, dict] = {path: {"path": path, "children": []}}
        for entry in flat:
            node: dict = {"path": entry["path"]}
            if entry["file_type"] == "directory":
                node["children"] = []
            nodes[entry["path"]] = node
            parent = entry["parent_path"]
            if parent in nodes:
                nodes[parent].setdefault("children", []).append(node)
            else:
                nodes[path].setdefault("children", []).append(node)
        return nodes[path]

    def _ensure_parents(self, path: str) -> None:
        """Create directory manifests for all missing ancestors of *path*."""
        parts = path.strip("/").split("/")
        for i in range(len(parts) - 1):
            dir_path = "/" + "/".join(parts[: i + 1])
            existing = self._index.get_manifest_by_path(dir_path)
            if existing is None:
                now = datetime.now(timezone.utc).isoformat()
                parent = self._parent_of(dir_path)
                m = Manifest(
                    path=dir_path,
                    original_size=0,
                    block_size=0,
                    total_blocks=0,
                    created_at=now,
                    file_type="directory",
                    mode=0o040755,
                    mtime=now,
                    ctime=now,
                    atime=now,
                    version=0,
                    parent_path=parent,
                )
                self._index.save_manifest(m, assign_version=True)

    # --- symlinks ----------------------------------------------------------

    async def symlink(self, link_path: str, target_path: str) -> Manifest:
        """Create a symbolic link at *link_path* pointing to *target_path*."""
        now = datetime.now(timezone.utc).isoformat()
        parent = self._parent_of(link_path)
        manifest = Manifest(
            path=link_path,
            original_size=0,
            block_size=0,
            total_blocks=0,
            created_at=now,
            file_type="symlink",
            mode=0o120777,
            symlink_target=target_path,
            mtime=now,
            ctime=now,
            atime=now,
            version=0,
            parent_path=parent,
        )
        self._index.save_manifest(manifest, assign_version=True)
        return manifest

    async def readlink(self, path: str) -> str:
        """Return the target of a symlink."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None:
            raise FileNotFoundError(f"no manifest for path: {path}")
        if manifest.file_type != "symlink":
            raise OSError(f"not a symlink: {path}")
        return manifest.symlink_target

    # --- versioning --------------------------------------------------------

    async def get_version(
        self, path: str, version: int, passphrase: str,
    ) -> bytes:
        """Retrieve a specific version of a file."""
        manifest = self._index.get_manifest_by_path_version(path, version)
        if manifest is None:
            raise FileNotFoundError(
                f"no manifest for path {path!r} version {version}"
            )
        if manifest.file_type == "tombstone":
            raise FileNotFoundError(f"{path!r} version {version} is a deletion marker")
        blocks = sorted(manifest.blocks, key=lambda b: b.block_index)
        memo = KeyMemo()
        if len(blocks) <= 1:
            parts = [await self._decrypt_block(manifest, b, passphrase, memo) for b in blocks]
        else:
            parts = list(await asyncio.gather(
                *(self._decrypt_block(manifest, b, passphrase, memo) for b in blocks)
            ))
        data = b"".join(parts)
        self._check_integrity(manifest, len(blocks), data)
        return data

    async def list_versions(self, path: str) -> list[dict]:
        """Return version history for a path."""
        return self._index.list_versions(path)

    async def rollback(self, path: str, version: int) -> Manifest:
        """Restore a previous version by creating a new manifest with its blocks."""
        old = self._index.get_manifest_by_path_version(path, version)
        if old is None:
            raise FileNotFoundError(
                f"no manifest for path {path!r} version {version}"
            )
        if old.file_type == "tombstone":
            raise FileNotFoundError(f"{path!r} version {version} is a deletion marker")
        new = copy.deepcopy(old)
        new.manifest_id = uuid.uuid4().hex
        new.created_at = datetime.now(timezone.utc).isoformat()
        new.mtime = new.created_at
        try:
            self._index.save_derived_manifest(old.manifest_id, new)
        except LookupError:
            raise FileNotFoundError(f"{path!r} version {version} was deleted meanwhile") from None
        return new

    # --- recovery ----------------------------------------------------------

    def _recoverable(self, entry, force: bool) -> bool:
        """May recover() clean up after this journal entry?

        Never one this process is still running. One owned by another process that is alive is
        left alone too (it is a write in progress, not a crash), unless *force*. Anything whose
        owner is gone, or that predates owner tracking, is fair game.
        """
        if entry.journal_id in self._active_jids:
            return False
        owner = entry.owner_pid
        if owner is None or owner == os.getpid():
            return True
        return force or not pid_alive(owner)

    async def recover(self, *, force: bool = False) -> dict:
        """Clean up after writes that died, and retry chunk deletions that failed.

        Safe to run while other writes are in flight: it skips operations this process is still
        running and, by default, ones whose owning process is still alive (*force* overrides the
        latter, for an owner that is alive but known to be stuck). For each dead put it deletes
        the chunks the journal logged, plus any the backend can list under that put's manifest
        id; an entry whose chunks could not all be deleted stays open and is retried.

        With an encrypted index the journal only reaches disk when the index is written, so the
        chunk records made since then would be lost in a hard kill. Each is also appended to the
        index's chunk log (Index.wal_append); the records an earlier process left are restored
        here, before anything is cleaned up.
        """
        if self._journal is None:
            done, failed = await self._drain_pending()
            return {"recovered": 0, "cleaned_chunks": done, "failed_chunks": failed, "skipped_in_flight": 0}
        self._journal.restore_chunks(self._index.wal_read())
        cleaned_chunks = 0
        failed_chunks = 0
        recovered = 0
        skipped = 0
        attempted: set[tuple[str, str]] = set()
        for entry in self._journal.get_incomplete():
            if not self._recoverable(entry, force):
                skipped += 1
                continue
            candidates: dict[tuple[str, str], None] = {
                key: None for key in self._journal.get_chunks(entry.journal_id)
            }
            manifest = self._index.get_manifest(entry.manifest_id)
            if manifest is not None:
                still_used = self._index.chunk_locations_in_use(
                    {
                        (cr.adapter_name, cr.location)
                        for b in manifest.blocks for cr in b.chunks
                    },
                    {manifest.manifest_id},
                )
                for b in manifest.blocks:
                    for cr in b.chunks:
                        key = (cr.adapter_name, cr.location)
                        if key not in still_used:
                            candidates[key] = None

            # The journal logs a chunk only after its write returns, so one that landed an
            # instant before the process died is not in it. Chunks carry the put's manifest id,
            # so adapters that can list by id reveal those too. Best effort: an adapter that
            # cannot list never blocks recovery.
            for adapter in self._adapters:
                try:
                    listed = await asyncio.wait_for(
                        adapter.list_chunks(entry.manifest_id), timeout=self._adapter_timeout,
                    )
                except Exception:
                    continue
                for ref in listed:
                    if ref.adapter_name in self._adapter_map:
                        candidates.setdefault((ref.adapter_name, ref.location), None)
            # Sealed chunks carry no manifest id, so the listing above cannot see them. Their
            # correlation tag can be recomputed from the manifest id and the keys.
            for ref in await self._list_sealed_for(entry.manifest_id):
                candidates.setdefault((ref.adapter_name, ref.location), None)

            # Queue them like any other orphan; the drain claims each one first, so a chunk some
            # manifest references (a copy made meanwhile) is never deleted.
            if manifest is not None:
                # remove it first: the drain refuses to delete a chunk a manifest still references
                self._index.delete_manifest(manifest.manifest_id)
            if candidates:
                kept = self._not_needed_by_pools(list(candidates))
                candidates = {k: None for k in kept}
            if candidates:
                self._index.queue_deletes(list(candidates))
            attempted.update(candidates)
            done, failed = await self._drain_pending(list(candidates))
            self._journal.forget_chunks(entry.journal_id, list(candidates))
            cleaned_chunks += done
            failed_chunks += failed
            self._journal.rollback(entry.journal_id)
            recovered += 1

        await asyncio.to_thread(self._index.flush)  # the restored rows reach disk before their log goes
        self._index.wal_consume()  # restored above and acted on; the journal holds what is left
        # whatever else is still queued from earlier failed deletes (not what was just tried)
        done, failed = await self._drain_pending(
            [k for k in self._index.pending_deletes() if k not in attempted]
        )
        return {
            "recovered": recovered,
            "cleaned_chunks": cleaned_chunks + done,
            "failed_chunks": failed_chunks + failed,
            "skipped_in_flight": skipped,
        }

    def _not_needed_by_pools(self, keys: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Drop the keys whose chunk some file still uses through a RAID pool.

        A pool's piece on a member is referenced by the packed RaidRef a manifest holds, not by
        its own location, so the plain "is this location in the index" check cannot see it. This
        one opens every packed RaidRef in the index, so a piece found by listing a member is only
        deleted if no file's RaidRef names it.
        """
        from picard.raid import RaidRef
        needed: set[tuple[str, str]] = set()
        for _adapter, packed in self._index.pool_locations():
            try:
                ref = RaidRef.unpack(packed)
            except Exception:
                continue
            needed.update((r.adapter_name, r.location) for r in (*ref.refs, *ref.parity_refs))
        if not needed:
            return keys
        kept = []
        for adapter_name, location in keys:
            if (adapter_name, location) in needed:
                continue
            if location.startswith('{"refs"'):
                try:
                    ref = RaidRef.unpack(location)
                except Exception:
                    kept.append((adapter_name, location))
                    continue
                if any((r.adapter_name, r.location) in needed for r in (*ref.refs, *ref.parity_refs)):
                    continue
            kept.append((adapter_name, location))
        return kept

    def _tags_for(self, adapter_name: str, manifest_id: str) -> list[str]:
        """Every correlation tag a put of *manifest_id* could have sealed with: one per key
        version the adapter has had (rotation moves the current version up, never down)."""
        if self._key_ring is None:
            return []
        top = self._key_ring.current_version(adapter_name)
        return [
            derive_correlation_tag(self._key_ring.get_sub_key(adapter_name, v), manifest_id).hex()
            for v in range(1, top + 1)
        ]

    async def _list_sealed_for(self, manifest_id: str) -> list[StoredChunkRef]:
        found: list[StoredChunkRef] = []
        if self._key_ring is None:
            return found
        for adapter in self._adapters:
            tags = self._tags_for(adapter.profile().name, manifest_id)
            if not tags:
                continue
            try:
                listed = await asyncio.wait_for(adapter.list_sealed(tags), timeout=self._adapter_timeout)
            except Exception:
                continue  # best effort, like list_chunks
            found.extend(r for r in listed if r.adapter_name in self._adapter_map)
        return found

    async def gc(
        self, *, min_age: float = 3600.0, dry_run: bool = True, adapter: str | None = None,
        allow_empty_index: bool = False,
    ) -> dict:
        """Find chunks on the backends that no manifest references, and delete them.

        recover() cleans up after a put it knows about; this is the backstop for what it cannot
        see (an adapter that cannot list a put's sealed chunks, a journal lost with an encrypted
        index). A chunk is only touched when ALL of these hold: its adapter can enumerate and
        date its chunks; it is older than *min_age* seconds (so a write still in flight is
        safe); no manifest in the index references it; no journaled put that is still running
        has logged it. *dry_run* (the default) only reports.

        An index that holds no manifests at all is refused unless *allow_empty_index*: a lost
        or freshly replaced index would make every chunk look unreferenced.
        """
        if not allow_empty_index and not self._index.has_any_manifest():
            raise ValueError(
                "the index holds no files, so every chunk on the backends would look unreferenced; "
                "refusing. Pass allow_empty_index only if the backends really hold nothing but garbage."
            )
        names = [a.profile().name for a in self._adapters]
        if adapter is not None and adapter not in names:
            raise KeyError(f"no such adapter: {adapter}")
        now = time.time()
        protected: set[tuple[str, str]] = set()
        if self._journal is not None:
            for entry in self._journal.get_incomplete():
                if not self._recoverable(entry, False):
                    protected.update(self._journal.get_chunks(entry.journal_id))
        report: dict = {
            "scanned": 0, "referenced": 0, "too_new": 0, "protected": 0, "unreferenced": 0,
            "deleted": 0, "failed": 0, "dry_run": dry_run, "skipped_adapters": [], "candidates": [],
        }
        for a in self._adapters:
            name = a.profile().name
            if adapter is not None and name != adapter:
                continue
            try:
                listing = await asyncio.wait_for(a.iter_chunks(), timeout=self._adapter_timeout * 10)
            except Exception:
                report["skipped_adapters"].append(name)
                continue
            keys = [(ref.adapter_name, ref.location) for ref, _ in listing]
            in_use = self._index.chunk_locations_in_use(set(keys), set())
            garbage: list[tuple[str, str]] = []
            for (ref, mtime), key in zip(listing, keys):
                report["scanned"] += 1
                if key in in_use:
                    report["referenced"] += 1
                elif mtime is None or now - mtime < min_age:
                    report["too_new"] += 1
                elif key in protected:
                    report["protected"] += 1
                else:
                    report["unreferenced"] += 1
                    garbage.append(key)
            # (a packed RaidRef a manifest holds is not the member piece's own location)
            before = len(garbage)
            garbage = self._not_needed_by_pools(garbage)
            report["unreferenced"] -= before - len(garbage)
            report["referenced"] += before - len(garbage)
            report["candidates"].extend(f"{n}:{loc}" for n, loc in garbage)
            if garbage and not dry_run:
                self._index.queue_deletes(garbage)
                done, failed = await self._drain_pending(garbage)
                report["deleted"] += done
                report["failed"] += failed
        return report

    # --- internal ----------------------------------------------------------

    @staticmethod
    def _parent_of(path: str) -> str:
        parts = path.rsplit("/", 1)
        return parts[0] if len(parts) > 1 and parts[0] else "/"

    def _resolve_path(
        self, path: str, follow_symlinks: bool = True,
    ) -> Manifest | None:
        """Resolve *path*, following symlinks up to 40 levels deep."""
        manifest = self._index.get_manifest_by_path(path)
        if manifest is None or not follow_symlinks:
            return manifest
        depth = 0
        while manifest is not None and manifest.file_type == "symlink":
            depth += 1
            if depth > 40:
                raise OSError("too many levels of symbolic links")
            manifest = self._index.get_manifest_by_path(manifest.symlink_target)
        return manifest

    async def _decrypt_block(
        self, manifest: Manifest, block: BlockRecord, passphrase: str,
        memo: KeyMemo | None = None,
    ) -> bytes:
        """Decrypt a single block, using the block cache if available."""
        if self._block_cache is not None:
            cached = self._block_cache.get(manifest.manifest_id, block.block_index)
            if cached is not None:
                return cached

        async def _fetch_chunk(cr):
            wire_str, adapter_name = await self._read_chunk_following_moves(manifest, block.block_index, cr)
            encoded = self._decode_wire(adapter_name, wire_str)
            return Chunk.decode(encoded)

        if len(block.chunks) == 1:
            raw_chunks = [await _fetch_chunk(block.chunks[0])]
        else:
            raw_chunks = list(
                await asyncio.gather(*(_fetch_chunk(cr) for cr in block.chunks))
            )
        ct = reassemble(
            raw_chunks, expected_total=len(block.chunks),
            expected_block=block.block_index,
        )
        if not hmac.compare_digest(block_digest(ct), block.digest):
            raise ValueError(
                f"block {block.block_index} digest mismatch — data may be corrupted"
            )
        # Argon2id is CPU and memory heavy: keep it off the event loop and
        # bound how many run at once. A shared memo makes the blocks of one
        # file (they share a salt in the v3 format) derive their key once.
        async with self._kdf_slot():
            pt = await asyncio.to_thread(
                decrypt, ct, passphrase,
                block_index=block.block_index, memo=memo or KeyMemo(),
            )

        if self._block_cache is not None:
            self._block_cache.put(manifest.manifest_id, block.block_index, pt)

        return pt

    async def _encrypt_block(
        self, plaintext: bytes, passphrase: str, bi: int, ctx: _WriteCtx | None,
    ) -> bytes:
        if self._per_file_kdf and ctx is not None:
            if ctx.file_key is None:
                async with ctx.lock:
                    if ctx.file_key is None:
                        async with self._kdf_slot():
                            ctx.file_key = await asyncio.to_thread(new_file_key, passphrase)
            if len(plaintext) < _INLINE_CRYPTO_LIMIT:
                return encrypt(plaintext, passphrase, file_key=ctx.file_key, block_index=bi)
            return await asyncio.to_thread(
                encrypt, plaintext, passphrase, file_key=ctx.file_key, block_index=bi,
            )
        async with self._kdf_slot():
            return await asyncio.to_thread(encrypt, plaintext, passphrase)

    async def _scatter_block(
        self, manifest: Manifest, bi: int, plaintext_block: bytes, passphrase: str,
        ctx: _WriteCtx | None = None,
    ) -> None:
        """Encrypt, chunk, and scatter a single block, appending to manifest."""
        ct = await self._encrypt_block(plaintext_block, passphrase, bi, ctx)
        digest = block_digest(ct)
        block = BlockRecord(block_index=bi, digest=digest, size_bytes=len(ct))
        adapter = self._pick_adapter()
        prof = adapter.profile()
        limit = prof.max_chunk_bytes
        if self._key_ring:
            # The sealed envelope adds ENVELOPE_OVERHEAD bytes and is then hex
            # encoded (two characters per byte); size the chunk so the string
            # handed to the adapter still fits its limit.
            limit = limit // 2 - MAX_ENVELOPE_OVERHEAD
        chunks = chunkify(ct, manifest.manifest_id, bi, limit)

        async def _write_one(chunk):
            encoded = chunk.encode()
            if self._key_ring:
                sub_key = self._key_ring.current_sub_key(prof.name)
                wire = seal(encoded, sub_key, manifest.manifest_id)
                wire_str = wire.hex()
            else:
                wire_str = encoded
            ref = await asyncio.wait_for(
                adapter.write_chunk(wire_str), timeout=self._adapter_timeout
            )
            if self._journal is not None and ctx is not None and ctx.jid:
                # Logged before anything else can fail, so a crash after this
                # point leaves a record recover() can act on.
                self._journal.record_chunk(ctx.jid, ref.adapter_name, ref.location)
                self._index.wal_append(ctx.jid, ref.adapter_name, ref.location)
                await self._journal_checkpoint(ctx)
            chunk_digest = hashlib.sha256(
                wire_str.encode() if isinstance(wire_str, str) else wire_str
            ).hexdigest()
            return ChunkRecord(
                chunk_index=chunk.chunk_index,
                adapter_name=ref.adapter_name,
                location=ref.location,
                status=ChunkStatus.STORED,
                size_bytes=len(wire_str),
                digest=chunk_digest,
            )

        if len(chunks) == 1:
            block.chunks.append(await _write_one(chunks[0]))
        else:
            results = await asyncio.gather(
                *(_write_one(c) for c in chunks), return_exceptions=True,
            )
            failed = [r for r in results if isinstance(r, BaseException)]
            written = [r for r in results if isinstance(r, ChunkRecord)]
            if failed:
                # Chunks of this block that did land are not in the manifest
                # yet, so nothing else would ever delete them.
                await self._delete_records(written)
                raise failed[0]
            block.chunks.extend(sorted(written, key=lambda r: r.chunk_index))
        manifest.blocks.append(block)

    async def _delete_records(self, records: Sequence[ChunkRecord]) -> int:
        """Best-effort delete of chunks; returns how many were removed."""
        coros = []
        for cr in records:
            try:
                adapter = self._adapter_by_name(cr.adapter_name)
            except LookupError:
                continue
            ref = StoredChunkRef(adapter_name=cr.adapter_name, location=cr.location)
            coros.append(adapter.delete_chunk(ref))
        if not coros:
            return 0
        results = await asyncio.gather(*coros, return_exceptions=True)
        return sum(1 for r in results if r is True)

    async def _abort_put(self, manifest: Manifest, jid: str | None) -> None:
        """Undo a put that failed or was cancelled.

        Removes what the manifest knows about, then everything the journal saw
        written. If a backend refuses a delete the journal entry stays open so
        recover() retries, instead of forgetting a chunk nobody else will find.
        """
        await self._discard_chunks(manifest)
        if self._journal is None or not jid:
            return
        remaining = 0
        gone: list[tuple[str, str]] = []
        for adapter_name, location in self._journal.get_chunks(jid):
            try:
                adapter = self._adapter_by_name(adapter_name)
                await adapter.delete_chunk(
                    StoredChunkRef(adapter_name=adapter_name, location=location)
                )
            except Exception:
                remaining += 1
                continue
            gone.append((adapter_name, location))
        if gone:
            self._journal.forget_chunks(jid, gone)
        if remaining == 0:
            self._journal.rollback(jid)

    async def _discard_chunks(self, manifest: Manifest) -> None:
        """Remove every chunk a failed put already wrote."""
        await self._delete_records(
            [cr for block in manifest.blocks for cr in block.chunks]
        )

    @staticmethod
    def _check_integrity(manifest: Manifest, block_count: int, data: bytes) -> None:
        """Refuse to return data that does not match what was stored."""
        if block_count != manifest.total_blocks:
            raise ValueError(
                f"{manifest.path}: index holds {block_count} of "
                f"{manifest.total_blocks} blocks, refusing partial read"
            )
        if manifest.plaintext_hash and not hmac.compare_digest(
            hashlib.sha256(data).hexdigest(), manifest.plaintext_hash
        ):
            raise ValueError(f"{manifest.path}: plaintext hash mismatch")

    async def _read_chunk_following_moves(
        self, manifest: Manifest, block_index: int, cr: ChunkRecord,
    ) -> tuple[str, str]:
        """Read a chunk; if that fails because reseal moved it meanwhile, read it where it is now.

        The manifest a reader holds can be a moment older than the index: reseal writes the new
        chunk, switches the index, then deletes the old one, so the old location can vanish under
        a read that started earlier. Returns (wire string, adapter name it was read from).
        """
        adapter = self._adapter_by_name(cr.adapter_name)
        try:
            wire = await asyncio.wait_for(
                adapter.read_chunk(StoredChunkRef(adapter_name=cr.adapter_name, location=cr.location)),
                timeout=self._adapter_timeout,
            )
            return wire, cr.adapter_name
        except Exception:
            now = self._index.get_chunk_location(manifest.manifest_id, block_index, cr.chunk_index)
            if now is None or now == (cr.adapter_name, cr.location):
                raise
        adapter = self._adapter_by_name(now[0])
        wire = await asyncio.wait_for(
            adapter.read_chunk(StoredChunkRef(adapter_name=now[0], location=now[1])),
            timeout=self._adapter_timeout,
        )
        return wire, now[0]

    def _pick_adapter(self) -> Adapter:
        """Round-robin across all adapters."""
        adapter = self._adapters[self._next_adapter % len(self._adapters)]
        self._next_adapter += 1
        return adapter

    def _adapter_by_name(self, name: str) -> Adapter:
        adapter = self._adapter_map.get(name)
        if adapter is None:
            raise LookupError(f"no adapter named {name!r}")
        return adapter
