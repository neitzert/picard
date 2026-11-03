"""Regression tests for index persistence, rm/cp/mv semantics, and integrity.

Each test pins a bug found in the manual core review: encrypted index never
written by short-lived processes, cp/rollback sharing chunks that rm then
deleted, rm resurrecting the previous version, mv onto an existing path
losing the moved file, orphaned chunks after a failed put, and get() silently
returning truncated data.
"""
from __future__ import annotations

import os

import pytest

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.index import Index
from picard.journal import Journal
from picard.orchestrator import Orchestrator

PP = "pw"


class MemAdapter(Adapter):
    def __init__(self, name="mem", max_chunk=4096, fail_after=None):
        self.name, self.max_chunk, self.fail_after = name, max_chunk, fail_after
        self.store: dict[str, str] = {}
        self._n = 0

    def profile(self):
        return AdapterProfile(
            name=self.name, max_chunk_bytes=self.max_chunk, persistent=True,
            ordered=False, rate_limit_per_min=10**6,
        )

    async def write_chunk(self, s):
        if self.fail_after is not None and self._n >= self.fail_after:
            raise RuntimeError("backend died")
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(adapter=None, journal=True, index=None):
    idx = index or Index(":memory:")
    ad = adapter or MemAdapter()
    j = Journal(idx.connection, write_lock=idx.write_lock) if journal else None
    return Orchestrator([ad], idx, block_size=1024, journal=j), idx, ad


DATA = os.urandom(3000)  # three blocks at block_size=1024


@pytest.mark.asyncio
class TestEncryptedIndexPersists:
    async def test_put_survives_process_exit_without_close(self, tmp_path):
        db = tmp_path / "index.db"
        orch, idx, _ = make(index=Index(db, passphrase="idxpp"))
        await orch.put("/doc", b"hello", PP)
        # No close(), no flush(): this is what a one-shot CLI command does.
        reopened = Index(db, passphrase="idxpp")
        assert reopened.list_paths() == ["/doc"]

    async def test_without_journal_too(self, tmp_path):
        db = tmp_path / "index.db"
        orch, _, _ = make(index=Index(db, passphrase="idxpp"), journal=False)
        await orch.put("/doc", b"hello", PP)
        assert Index(db, passphrase="idxpp").list_paths() == ["/doc"]

    async def test_rm_is_persisted(self, tmp_path):
        db = tmp_path / "index.db"
        orch, _, _ = make(index=Index(db, passphrase="idxpp"))
        await orch.put("/doc", b"hello", PP)
        await orch.rm("/doc")
        assert Index(db, passphrase="idxpp").list_paths() == []

    async def test_wrong_passphrase_cannot_read_it(self, tmp_path):
        db = tmp_path / "index.db"
        orch, _, _ = make(index=Index(db, passphrase="idxpp"))
        await orch.put("/doc", b"hello", PP)
        with pytest.raises(Exception):
            Index(db, passphrase="nope")


@pytest.mark.asyncio
class TestSharedChunks:
    async def test_rm_source_keeps_copy_readable(self):
        orch, _, ad = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/a")
        assert await orch.get("/b", PP) == DATA

    async def test_rm_copy_keeps_source_readable(self):
        orch, _, _ = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/b")
        assert await orch.get("/a", PP) == DATA

    async def test_last_reference_frees_chunks(self):
        orch, _, ad = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/a")
        assert ad.store, "copy still needs the chunks"
        await orch.rm("/b")
        assert not ad.store, "nothing references them any more"

    async def test_rollback_does_not_endanger_old_version(self):
        orch, _, _ = make()
        await orch.put("/r", b"one", PP)
        await orch.put("/r", b"two", PP)
        await orch.rollback("/r", 1)
        assert await orch.get("/r", PP) == b"one"
        assert await orch.get_version("/r", 2, PP) == b"two"
        assert await orch.get_version("/r", 1, PP) == b"one"

    async def test_cp_over_existing_destination_wins(self):
        orch, _, _ = make()
        await orch.put("/a", b"new", PP)
        await orch.put("/b", b"old1", PP)
        await orch.put("/b", b"old2", PP)
        await orch.cp("/a", "/b")
        assert await orch.get("/b", PP) == b"new"


@pytest.mark.asyncio
class TestRm:
    async def test_rm_removes_every_version(self):
        orch, _, ad = make()
        await orch.put("/s", b"v1-old", PP)
        await orch.put("/s", b"v2-new", PP)
        assert await orch.rm("/s") is True
        assert await orch.ls() == []
        with pytest.raises(FileNotFoundError):
            await orch.get("/s", PP)
        assert not ad.store

    async def test_rm_latest_only_when_asked(self):
        orch, _, _ = make()
        await orch.put("/s", b"v1-old", PP)
        await orch.put("/s", b"v2-new", PP)
        await orch.rm("/s", all_versions=False)
        assert await orch.get("/s", PP) == b"v1-old"

    async def test_rm_missing_returns_false(self):
        orch, _, _ = make()
        assert await orch.rm("/nope") is False

    async def test_rm_with_a_backend_that_refuses_succeeds_and_queues_the_chunks(self):
        """The file is gone as soon as rm returns; undeletable chunks wait in a queue.

        Deleting the manifests first (in one transaction that also decides which chunks are
        orphaned) is what makes rm safe next to a concurrent cp; the price is that a backend
        outage no longer blocks the delete, it defers the cleanup.
        """
        orch, _, ad = make()
        await orch.put("/s", b"data", PP)
        held = len(ad.store)

        async def boom(ref):
            raise RuntimeError("backend down")

        ad.delete_chunk = boom
        assert await orch.rm("/s") is True
        assert await orch.ls() == []
        assert orch.pending_deletes() == held and len(ad.store) == held
        del ad.delete_chunk  # the backend is back
        result = await orch.recover()
        assert result["cleaned_chunks"] == held and result["failed_chunks"] == 0
        assert orch.pending_deletes() == 0 and ad.store == {}


@pytest.mark.asyncio
class TestMv:
    async def test_mv_onto_existing_replaces_it(self):
        orch, _, _ = make()
        await orch.put("/src", b"AAA", PP)
        await orch.put("/dst", b"B1", PP)
        await orch.put("/dst", b"B2-latest", PP)
        await orch.mv("/src", "/dst")
        assert await orch.get("/dst", PP) == b"AAA"
        assert "/src" not in await orch.ls()

    async def test_mv_moves_whole_history(self):
        orch, _, _ = make()
        await orch.put("/src", b"one", PP)
        await orch.put("/src", b"two", PP)
        await orch.mv("/src", "/dst")
        assert await orch.ls() == ["/dst"]
        assert await orch.get("/dst", PP) == b"two"
        versions = [v["version"] for v in await orch.list_versions("/dst")]
        assert versions == sorted(set(versions)) and len(versions) == 2

    async def test_mv_to_same_path_is_noop(self):
        orch, _, _ = make()
        await orch.put("/x", b"keep", PP)
        assert await orch.mv("/x", "/x") is True
        assert await orch.get("/x", PP) == b"keep"

    async def test_mv_missing_raises(self):
        orch, _, _ = make()
        with pytest.raises(FileNotFoundError):
            await orch.mv("/nope", "/dst")


@pytest.mark.asyncio
class TestFailedPutCleansUp:
    @pytest.mark.parametrize("journal", [True, False])
    async def test_no_orphans_after_backend_failure(self, journal):
        ad = MemAdapter(fail_after=3)
        orch, _, _ = make(adapter=ad, journal=journal)
        with pytest.raises(RuntimeError):
            await orch.put("/big", os.urandom(8000), PP)
        assert ad.store == {}
        assert await orch.ls() == []

    async def test_partial_block_is_cleaned(self):
        # max_chunk=200 splits each block into several chunks; failing in the
        # middle of a block must not strand the chunks that did land.
        ad = MemAdapter(max_chunk=200, fail_after=2)
        orch, _, _ = make(adapter=ad)
        with pytest.raises(RuntimeError):
            await orch.put("/big", os.urandom(1024), PP)
        assert ad.store == {}

    async def test_stream_failure_cleans_up(self):
        ad = MemAdapter(fail_after=2)
        orch, _, _ = make(adapter=ad)

        async def gen():
            for _ in range(6):
                yield os.urandom(1024)

        with pytest.raises(RuntimeError):
            await orch.put_stream("/s", gen(), PP)
        assert ad.store == {}


@pytest.mark.asyncio
class TestIntegrityOnRead:
    async def test_missing_block_in_index_is_an_error(self):
        orch, idx, _ = make()
        m = await orch.put("/t", DATA, PP)
        with idx.write_lock, idx.connection:
            idx.connection.execute(
                "DELETE FROM chunks WHERE manifest_id=? AND block_index=2", (m.manifest_id,))
            idx.connection.execute(
                "DELETE FROM blocks WHERE manifest_id=? AND block_index=2", (m.manifest_id,))
        with pytest.raises(ValueError, match="partial"):
            await orch.get("/t", PP)
        with pytest.raises(ValueError, match="partial"):
            async for _ in orch.get_stream("/t", PP):
                pass

    async def test_plaintext_hash_mismatch_is_an_error(self):
        orch, idx, _ = make()
        m = await orch.put("/t", DATA, PP)
        with idx.write_lock, idx.connection:
            idx.connection.execute(
                "UPDATE manifests SET plaintext_hash=? WHERE manifest_id=?",
                ("0" * 64, m.manifest_id))
        with pytest.raises(ValueError, match="hash"):
            await orch.get("/t", PP)
        with pytest.raises(ValueError, match="hash"):
            async for _ in orch.get_stream("/t", PP):
                pass

    async def test_old_manifest_without_hash_still_reads(self):
        orch, idx, _ = make()
        m = await orch.put("/t", DATA, PP)
        with idx.write_lock, idx.connection:
            idx.connection.execute(
                "UPDATE manifests SET plaintext_hash='' WHERE manifest_id=?", (m.manifest_id,))
        assert await orch.get("/t", PP) == DATA

    async def test_normal_roundtrips_still_work(self):
        orch, _, _ = make()
        await orch.put("/t", DATA, PP)
        assert await orch.get("/t", PP) == DATA
        assert b"".join([c async for c in orch.get_stream("/t", PP)]) == DATA
        assert await orch.get_version("/t", 1, PP) == DATA
        await orch.put("/empty", b"", PP)
        assert await orch.get("/empty", PP) == b""
