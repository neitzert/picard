"""A put that dies mid-way must not leave chunks nobody can find.

The manifest is saved only when a put commits, so after a crash the journal is
the only record of what was written. Each chunk is logged as it lands and
recover() deletes them. One test kills a real process with os._exit.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.index import Index
from picard.journal import Journal, JournalState
from picard.orchestrator import Orchestrator

PP = "pw"


def core(result):
    """The counts that matter, without the in-flight bookkeeping key."""
    return {k: result[k] for k in ("recovered", "cleaned_chunks", "failed_chunks")}


class MemAdapter(Adapter):
    def __init__(self, fail_after=None, undeletable=False):
        self.store: dict[str, str] = {}
        self.fail_after, self.undeletable, self._n = fail_after, undeletable, 0

    def profile(self):
        return AdapterProfile(name="mem", max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        if self.fail_after is not None and self._n >= self.fail_after:
            raise RuntimeError("backend died")
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name="mem", location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        if self.undeletable:
            raise RuntimeError("backend refuses deletes")
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(adapter=None):
    idx = Index(":memory:")
    j = Journal(idx.connection, write_lock=idx.write_lock)
    ad = adapter or MemAdapter()
    return Orchestrator([ad], idx, block_size=1024, journal=j), idx, j, ad


def chunk_rows(idx):
    return idx.connection.execute("SELECT COUNT(*) FROM journal_chunks").fetchone()[0]


class TestJournalChunks:
    def test_record_get_forget(self):
        idx = Index(":memory:")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        jid = j.begin("put", "/f", "m1")
        j.record_chunk(jid, "a", "loc1")
        j.record_chunk(jid, "a", "loc2")
        j.record_chunk(jid, "a", "loc2")  # idempotent
        assert sorted(j.get_chunks(jid)) == [("a", "loc1"), ("a", "loc2")]
        j.forget_chunks(jid, [("a", "loc1")])
        assert j.get_chunks(jid) == [("a", "loc2")]

    def test_commit_hands_the_chunks_to_the_manifest(self):
        idx = Index(":memory:")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        jid = j.begin("put", "/f", "m1")
        j.record_chunk(jid, "a", "loc1")
        j.commit(jid)
        assert j.get_chunks(jid) == []

    def test_rollback_drops_records_unless_asked_to_keep(self):
        idx = Index(":memory:")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        a, b = j.begin("put", "/a", "ma"), j.begin("put", "/b", "mb")
        j.record_chunk(a, "x", "1")
        j.record_chunk(b, "x", "2")
        j.rollback(a)
        j.rollback(b, keep_chunks=True)
        assert j.get_chunks(a) == [] and j.get_chunks(b) == [("x", "2")]

    def test_cleanup_removes_orphaned_rows(self):
        idx = Index(":memory:")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        jid = j.begin("put", "/a", "ma")
        j.record_chunk(jid, "x", "1")
        j.rollback(jid, keep_chunks=True)
        j.cleanup_committed()
        assert chunk_rows(idx) == 0


@pytest.mark.asyncio
class TestInProcess:
    async def test_committed_put_leaves_no_journal_rows(self):
        orch, idx, j, ad = make()
        await orch.put("/f", os.urandom(3000), PP)
        assert chunk_rows(idx) == 0 and ad.store

    async def test_failed_put_cleans_backend_and_journal(self):
        orch, idx, j, ad = make(MemAdapter(fail_after=3))
        with pytest.raises(RuntimeError):
            await orch.put("/f", os.urandom(8000), PP)
        assert ad.store == {} and chunk_rows(idx) == 0
        assert j.get_incomplete() == []

    async def test_cancelled_put_cleans_up_too(self):
        class Slow(MemAdapter):
            async def write_chunk(self, s):
                if self._n == 2:
                    await asyncio.sleep(30)  # cancelled mid-write, like Ctrl-C
                return await super().write_chunk(s)

        ad = Slow()
        orch, idx, j, _ = make(ad)
        task = asyncio.create_task(orch.put("/f", os.urandom(8000), PP))
        for _ in range(200):
            await asyncio.sleep(0.01)
            if ad._n >= 2:
                break
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert ad.store == {} and chunk_rows(idx) == 0

    async def test_undeletable_chunks_keep_the_entry_open(self):
        ad = MemAdapter(fail_after=3, undeletable=True)
        orch, idx, j, _ = make(ad)
        with pytest.raises(RuntimeError):
            await orch.put("/f", os.urandom(8000), PP)
        assert len(j.get_incomplete()) == 1 and chunk_rows(idx) == 3
        ad.undeletable = False
        result = await orch.recover()
        assert core(result) == {"recovered": 1, "cleaned_chunks": 3, "failed_chunks": 0}
        assert ad.store == {} and j.get_incomplete() == []


@pytest.mark.asyncio
class TestRecover:
    async def _interrupted(self, n_chunks=4):
        """State a killed process leaves: chunks on the backend, journal entry open."""
        orch, idx, j, ad = make()
        jid = j.begin("put", "/f", "never-saved")
        j.mark_in_progress(jid, {"last_block": 1})
        for i in range(n_chunks):
            ref = await ad.write_chunk(f"chunk-{i}")
            j.record_chunk(jid, ref.adapter_name, ref.location)
        return orch, idx, j, ad, jid

    async def test_recover_deletes_the_orphans(self):
        orch, idx, j, ad, jid = await self._interrupted(4)
        result = await orch.recover()
        assert core(result) == {"recovered": 1, "cleaned_chunks": 4, "failed_chunks": 0}
        assert ad.store == {}
        assert j.get_incomplete() == [] and chunk_rows(idx) == 0

    async def test_recover_is_a_noop_when_nothing_is_open(self):
        orch, idx, j, ad = make()
        await orch.put("/f", os.urandom(2000), PP)
        before = dict(ad.store)
        assert core(await orch.recover()) == {"recovered": 0, "cleaned_chunks": 0, "failed_chunks": 0}
        assert ad.store == before
        assert await orch.get("/f", PP)

    async def test_recover_never_touches_committed_files(self):
        orch, idx, j, ad, jid = await self._interrupted(3)
        data = os.urandom(3000)
        await orch.put("/keep", data, PP)
        await orch.recover()
        assert await orch.get("/keep", PP) == data

    async def test_failed_deletes_are_queued_and_the_next_recover_finishes_them(self):
        orch, idx, j, ad, jid = await self._interrupted(3)
        ad.undeletable = True
        result = await orch.recover()
        assert result["recovered"] == 1 and result["failed_chunks"] == 3
        assert j.get_incomplete() == [] and len(ad.store) == 3
        assert orch.pending_deletes() == 3
        ad.undeletable = False
        result = await orch.recover()
        assert core(result) == {"recovered": 0, "cleaned_chunks": 3, "failed_chunks": 0}
        assert ad.store == {} and orch.pending_deletes() == 0

    async def test_partial_failure_only_retries_what_is_left(self):
        orch, idx, j, ad, jid = await self._interrupted(4)
        real_delete = ad.delete_chunk
        locs = sorted(ad.store)

        async def flaky(ref):
            if ref.location == locs[0]:
                raise RuntimeError("one bad chunk")
            return await real_delete(ref)

        ad.delete_chunk = flaky
        result = await orch.recover()
        assert result["cleaned_chunks"] == 3 and result["failed_chunks"] == 1
        assert idx.pending_deletes() == [("mem", locs[0])], "only the chunk that failed stays queued"
        ad.delete_chunk = real_delete
        again = await orch.recover()
        assert again["cleaned_chunks"] == 1 and again["failed_chunks"] == 0
        assert ad.store == {} and orch.pending_deletes() == 0

    async def test_chunk_that_landed_just_before_the_kill_is_found_by_listing(self):
        class Listing(MemAdapter):
            async def list_chunks(self, manifest_id):
                return [
                    StoredChunkRef(adapter_name="mem", location=loc)
                    for loc, s in self.store.items() if f":{manifest_id}:" in s
                ]

        ad = Listing()
        orch, idx, j, _ = make(ad)
        jid = j.begin("put", "/f", "m-killed")
        logged = await ad.write_chunk("PCHK:1:m-killed:0:0:2:AAAA")
        j.record_chunk(jid, logged.adapter_name, logged.location)
        await ad.write_chunk("PCHK:1:m-killed:0:1:2:BBBB")  # landed, never logged
        other = await ad.write_chunk("PCHK:1:someone-else:0:0:1:CCCC")
        result = await orch.recover()
        assert result["recovered"] == 1 and result["cleaned_chunks"] == 2
        assert list(ad.store) == [other.location], "only the dead put's chunks go"

    async def test_adapters_that_cannot_list_do_not_block_recovery(self):
        class Broken(MemAdapter):
            async def list_chunks(self, manifest_id):
                raise NotImplementedError

        orch, idx, j, ad = make(Broken())
        jid = j.begin("put", "/f", "m1")
        ref = await ad.write_chunk("x")
        j.record_chunk(jid, ref.adapter_name, ref.location)
        assert (await orch.recover())["recovered"] == 1

    async def test_no_journal_means_nothing_to_do(self):
        orch = Orchestrator([MemAdapter()], Index(":memory:"))
        assert core(await orch.recover()) == {"recovered": 0, "cleaned_chunks": 0, "failed_chunks": 0}


CRASH_SCRIPT = textwrap.dedent('''
    import asyncio, os, sys
    from pathlib import Path
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.index import Index
    from picard.journal import Journal
    from picard.orchestrator import Orchestrator

    root = Path(sys.argv[1])

    class Dying(FilesystemAdapter):
        n = 0
        async def write_chunk(self, s):
            ref = await super().write_chunk(s)
            Dying.n += 1
            if Dying.n == 5:
                os._exit(1)          # the process is gone, nothing runs after this
            return ref

    async def main():
        idx = Index(root / "index.db")
        orch = Orchestrator([Dying(root / "chunks")], idx, block_size=1024,
                            journal=Journal(idx.connection, write_lock=idx.write_lock))
        await orch.put("/big", os.urandom(20000), "pw")

    asyncio.run(main())
''')


@pytest.mark.asyncio
async def test_a_killed_process_is_cleaned_up_by_the_next_run(tmp_path):
    script = tmp_path / "crash.py"
    script.write_text(CRASH_SCRIPT, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(script), str(tmp_path)],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1, proc.stderr
    chunks = [p for p in (tmp_path / "chunks").rglob("*") if p.is_file()]
    assert len(chunks) >= 4, "the dying process should have left chunks behind"

    from picard.adapters.filesystem import FilesystemAdapter
    idx = Index(tmp_path / "index.db")
    orch = Orchestrator([FilesystemAdapter(tmp_path / "chunks")], idx, block_size=1024,
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    assert idx.list_paths() == []  # the manifest was never saved
    result = await orch.recover()
    assert result["recovered"] == 1 and result["cleaned_chunks"] >= 4
    assert [p for p in (tmp_path / "chunks").rglob("*") if p.is_file()] == []
