"""Writers, deleters, resealers and recoverers running at the same time.

What used to go wrong:
  * two puts to one path both read "next version = N" and saved the same version;
  * rm decided a chunk was unused, then a concurrent cp referenced it, then rm deleted it;
  * reseal moved a chunk under a reader that still held the old location;
  * recover() could not tell a put that crashed from one still running and deleted its chunks;
  * two processes sharing an encrypted index silently overwrote each other.
"""
from __future__ import annotations

import asyncio
import os
import random
import re
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, load_master_key
from picard.manifest import Manifest
from picard.orchestrator import Orchestrator
from picard.proc import pid_alive

PP = "pw"
MASTER = load_master_key(passphrase="master")


class SlowAdapter(Adapter):
    """In-memory backend whose operations take a (jittered) while, so tasks interleave."""

    def __init__(self, name="mem", jitter=0.0, seed=0):
        self.name = name
        self.store: dict[str, str] = {}
        self.jitter = jitter
        self.rng = random.Random(seed)
        self._n = 0
        self.gate: asyncio.Event | None = None  # when set, writes wait for it

    def profile(self):
        return AdapterProfile(name=self.name, max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def _nap(self):
        await asyncio.sleep(self.rng.random() * self.jitter if self.jitter else 0)

    async def write_chunk(self, s):
        await self._nap()
        if self.gate is not None:
            await self.gate.wait()
        self._n += 1
        loc = f"{self.name}://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        await self._nap()
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        await self._nap()
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(jitter=0.0, seed=0, journal=True, sealed=False, rm_mode="purge", idx=None, ad=None):
    idx = idx or Index(":memory:")
    ad = ad or SlowAdapter(jitter=jitter, seed=seed)
    j = Journal(idx.connection, write_lock=idx.write_lock) if journal else None
    orch = Orchestrator([ad], idx, block_size=1024, journal=j, rm_mode=rm_mode,
                        key_ring=KeyRing(MASTER) if sealed else None)
    return orch, idx, ad


def referenced(idx):
    return set(idx.list_chunk_refs())


def assert_no_leaks(idx, ad):
    """Every chunk on the backend is referenced, and every referenced chunk is on the backend."""
    refs = {loc for _a, loc in referenced(idx)}
    assert set(ad.store) == refs, f"leaked={set(ad.store) - refs} missing={refs - set(ad.store)}"


# =============================== version numbers =============================================


@pytest.mark.asyncio
class TestVersionAssignment:
    @pytest.mark.parametrize("journal", [True, False])
    async def test_concurrent_puts_to_one_path_get_distinct_consecutive_versions(self, journal):
        orch, idx, ad = make(jitter=0.01, journal=journal)
        n = 20
        manifests = await asyncio.gather(*(
            orch.put("/shared", f"writer-{i}".encode() * 40, PP) for i in range(n)
        ))
        versions = sorted(m.version for m in manifests)
        assert versions == list(range(1, n + 1))
        assert [v["version"] for v in await orch.list_versions("/shared")] == versions
        newest = max(manifests, key=lambda m: m.version)
        assert await orch.get("/shared", PP) == f"writer-{manifests.index(newest)}".encode() * 40

    async def test_streaming_puts_too(self):
        orch, idx, ad = make(jitter=0.005)

        async def stream(i):
            async def gen():
                for _ in range(3):
                    yield f"s{i}".encode() * 400
            return await orch.put_stream("/s", gen(), PP)

        ms = await asyncio.gather(*(stream(i) for i in range(10)))
        assert sorted(m.version for m in ms) == list(range(1, 11))

    async def test_mixed_operations_on_one_path_never_duplicate_a_version(self):
        orch, idx, ad = make(jitter=0.005, rm_mode="tombstone")
        await orch.put("/p", b"seed", PP)
        ops = []
        for i in range(8):
            ops.append(orch.put("/p", f"w{i}".encode() * 30, PP))
            ops.append(orch.rm("/p"))
            ops.append(orch.cp("/p", f"/copy{i}"))
        await asyncio.gather(*ops, return_exceptions=True)
        versions = [m.version for m in idx.get_manifests_by_path("/p")]
        assert len(versions) == len(set(versions)), versions

    async def test_save_assigns_inside_the_transaction(self):
        idx = Index(":memory:")
        a, b = Manifest(path="/x", parent_path="/"), Manifest(path="/x", parent_path="/")
        idx.save_manifest(a, assign_version=True)
        idx.save_manifest(b, assign_version=True)
        assert (a.version, b.version) == (1, 2)


PUT_SCRIPT = textwrap.dedent('''
    import asyncio, sys
    from pathlib import Path
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.index import Index
    from picard.journal import Journal
    from picard.orchestrator import Orchestrator

    root, who, n = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])

    async def main():
        idx = Index(root / "index.db")
        orch = Orchestrator([FilesystemAdapter(root / "chunks")], idx, block_size=1024,
                            journal=Journal(idx.connection, write_lock=idx.write_lock))
        for i in range(n):
            await orch.put("/shared", f"proc{who}-seq{i}".encode() * 60, "pw")
        idx.close()

    asyncio.run(main())
''')


class TestAcrossProcesses:
    def test_many_processes_putting_to_one_path(self, tmp_path):
        script = tmp_path / "put.py"
        script.write_text(PUT_SCRIPT, encoding="utf-8")
        procs, per = 4, 6
        children = [
            subprocess.Popen([sys.executable, str(script), str(tmp_path), str(p), str(per)],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for p in range(procs)
        ]
        outputs = [c.communicate(timeout=240)[0] for c in children]
        assert all(c.returncode == 0 for c in children), outputs

        from picard.adapters.filesystem import FilesystemAdapter
        idx = Index(tmp_path / "index.db")
        orch = Orchestrator([FilesystemAdapter(tmp_path / "chunks")], idx, block_size=1024)
        versions = [v["version"] for v in asyncio.run(orch.list_versions("/shared"))]
        assert versions == list(range(1, procs * per + 1)), "a version number was used twice or skipped"
        seen = set()
        for v in versions:
            body = asyncio.run(orch.get_version("/shared", v, PP)).decode()
            m = re.fullmatch(r"(proc(\d)-seq(\d))+", body)
            assert m, body[:40]
            seen.add(body[:body.index("proc", 1) if body.count("proc") > 1 else len(body)])
        assert len(seen) == procs * per, "every put's content is intact and distinct"

    def test_recover_in_one_process_does_not_destroy_another_processes_writes(self, tmp_path):
        script = tmp_path / "put.py"
        script.write_text(PUT_SCRIPT, encoding="utf-8")
        recover_script = tmp_path / "rec.py"
        recover_script.write_text(textwrap.dedent('''
            import asyncio, sys, time
            from pathlib import Path
            from picard.adapters.filesystem import FilesystemAdapter
            from picard.index import Index
            from picard.journal import Journal
            from picard.orchestrator import Orchestrator
            root = Path(sys.argv[1])
            async def main():
                idx = Index(root / "index.db")
                orch = Orchestrator([FilesystemAdapter(root / "chunks")], idx, block_size=1024,
                                    journal=Journal(idx.connection, write_lock=idx.write_lock))
                end = time.time() + float(sys.argv[2])
                total = 0
                while time.time() < end:
                    r = await orch.recover()
                    total += r["recovered"]
                    await asyncio.sleep(0.02)
                print("recovered", total)
            asyncio.run(main())
        '''), encoding="utf-8")
        writers = [subprocess.Popen([sys.executable, str(script), str(tmp_path), str(p), "8"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for p in range(2)]
        rec = subprocess.Popen([sys.executable, str(recover_script), str(tmp_path), "8"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        outs = [w.communicate(timeout=240)[0] for w in writers]
        rec_out = rec.communicate(timeout=240)[0]
        assert all(w.returncode == 0 for w in writers), outs
        assert rec.returncode == 0, rec_out
        assert "recovered 0" in rec_out, "recover must not treat a live writer's puts as crashed"

        from picard.adapters.filesystem import FilesystemAdapter
        idx = Index(tmp_path / "index.db")
        orch = Orchestrator([FilesystemAdapter(tmp_path / "chunks")], idx, block_size=1024)
        versions = [v["version"] for v in asyncio.run(orch.list_versions("/shared"))]
        assert versions == list(range(1, 17))
        for v in versions:
            assert asyncio.run(orch.get_version("/shared", v, PP)), v


# =============================== deleting next to copying ====================================


@pytest.mark.asyncio
class TestDeleteNextToCopy:
    @pytest.mark.parametrize("delay", [0.0, 0.001, 0.003, 0.006, 0.01])
    async def test_a_copy_racing_a_delete_is_never_left_dangling(self, delay):
        for trial in range(12):
            orch, idx, ad = make(jitter=0.01, seed=trial)
            data = os.urandom(3000)
            await orch.put("/a", data, PP)

            async def copier():
                await asyncio.sleep(delay)
                try:
                    await orch.cp("/a", "/b")
                except FileNotFoundError:
                    pass  # lost the race: the source was already deleted, which is fine

            await asyncio.gather(orch.rm("/a"), copier())
            await orch.recover()
            if idx.get_manifest_by_path("/b") is not None:
                assert await orch.get("/b", PP) == data, f"trial {trial}: /b exists but its chunks are gone"
            assert_no_leaks(idx, ad)

    async def test_rollback_racing_a_purge(self):
        for trial in range(10):
            orch, idx, ad = make(jitter=0.01, seed=trial, rm_mode="tombstone")
            await orch.put("/f", b"one" * 400, PP)
            await orch.put("/f", b"two" * 400, PP)

            async def roller():
                await asyncio.sleep(0.002 * (trial % 4))
                try:
                    await orch.rollback("/f", 1)
                except FileNotFoundError:
                    pass

            await asyncio.gather(orch.purge("/f"), roller())
            await orch.recover()
            live = idx.get_manifest_by_path("/f")
            if live is not None:
                assert await orch.get("/f", PP)
            assert_no_leaks(idx, ad)

    async def test_prune_next_to_writers_and_copies(self):
        orch, idx, ad = make(jitter=0.005)
        for i in range(6):
            await orch.put("/f", f"v{i}".encode() * 300, PP)
        await asyncio.gather(
            orch.prune("/f", keep=2),
            *(orch.cp("/f", f"/c{i}") for i in range(4)),
            orch.put("/f", b"newest" * 300, PP),
        )
        await orch.recover()
        assert await orch.get("/f", PP) == b"newest" * 300
        for i in range(4):
            assert await orch.get(f"/c{i}", PP)
        assert_no_leaks(idx, ad)

    async def test_shared_chunks_survive_deleting_every_other_holder(self):
        orch, idx, ad = make(jitter=0.003)
        data = os.urandom(2500)
        await orch.put("/orig", data, PP)
        await asyncio.gather(*(orch.cp("/orig", f"/c{i}") for i in range(6)))
        await asyncio.gather(orch.rm("/orig"), *(orch.rm(f"/c{i}") for i in range(5)))
        assert await orch.get("/c5", PP) == data
        assert_no_leaks(idx, ad)
        await orch.rm("/c5")
        assert ad.store == {}


@pytest.mark.asyncio
class TestDeleteOutbox:
    async def test_orphans_are_decided_atomically_and_shared_chunks_are_not_orphans(self):
        orch, idx, ad = make()
        await orch.put("/a", os.urandom(2500), PP)
        await orch.cp("/a", "/b")
        a = idx.get_manifest_by_path("/a")
        assert idx.remove_manifests([a.manifest_id]) == [], "the copy still uses every chunk"
        b = idx.get_manifest_by_path("/b")
        orphans = idx.remove_manifests([b.manifest_id])
        assert len(orphans) == 3 and idx.pending_delete_count() == 3

    async def test_a_crash_between_the_index_change_and_the_backend_delete_loses_nothing(self, tmp_path):
        idx_path = tmp_path / "i.db"
        orch, idx, ad = make(idx=Index(idx_path))
        await orch.put("/f", os.urandom(2500), PP)
        held = dict(ad.store)
        m = idx.get_manifest_by_path("/f")
        idx.remove_manifests([m.manifest_id])   # ...and the process dies before touching the backend
        idx.close()
        # next process
        orch2, idx2, _ = make(idx=Index(idx_path), ad=ad)
        assert idx2.pending_delete_count() == len(held) and ad.store == held
        result = await orch2.recover()
        assert result["cleaned_chunks"] == len(held) and ad.store == {}
        assert orch2.pending_deletes() == 0

    async def test_a_location_that_is_referenced_again_is_not_deleted(self):
        idx = Index(":memory:")
        idx.queue_deletes([("mem", "mem://1")])
        from picard.manifest import BlockRecord, ChunkRecord
        idx.save_manifest(Manifest(path="/x", parent_path="/", blocks=[
            BlockRecord(0, "d", 1, [ChunkRecord(0, "mem", "mem://1")])]))
        assert idx.pending_delete_count() == 0, "saving a manifest that uses it cancels the queued delete"
        idx.queue_deletes([("mem", "mem://1")])
        assert idx.claim_pending("mem", "mem://1") is False and idx.pending_delete_count() == 0

    async def test_many_manifests_at_once(self):
        idx = Index(":memory:")
        from picard.manifest import BlockRecord, ChunkRecord
        ids = []
        for i in range(450):  # more than one SQL batch
            m = Manifest(path=f"/f{i}", parent_path="/", blocks=[
                BlockRecord(0, "d", 1, [ChunkRecord(0, "mem", f"mem://{i}")])])
            idx.save_manifest(m)
            ids.append(m.manifest_id)
        assert len(idx.remove_manifests(ids)) == 450 and idx.pending_delete_count() == 450
        assert idx.list_paths() == []

    async def test_derived_manifest_needs_a_living_source(self):
        orch, idx, ad = make()
        await orch.put("/a", b"data" * 100, PP)
        src = idx.get_manifest_by_path("/a")
        idx.remove_manifests([src.manifest_id])
        import copy
        clone = copy.deepcopy(src)
        clone.manifest_id, clone.path = "new-id", "/b"
        with pytest.raises(LookupError):
            idx.save_derived_manifest(src.manifest_id, clone)
        assert idx.get_manifest_by_path("/b") is None
        with pytest.raises(FileNotFoundError):
            await orch.cp("/a", "/b")


@pytest.mark.asyncio
class TestAtomicMove:
    async def test_all_versions_move_or_none_do(self):
        orch, idx, ad = make()
        for i in range(4):
            await orch.put("/src", f"v{i}".encode() * 50, PP)
        real = idx._conn

        class Flaky:
            """Fails the third UPDATE, as a crash part-way through would."""
            def __init__(self, inner):
                self.inner, self.updates = inner, 0

            def execute(self, sql, *a):
                if sql.lstrip().upper().startswith("UPDATE MANIFESTS"):
                    self.updates += 1
                    if self.updates == 3:
                        raise RuntimeError("crash")
                return self.inner.execute(sql, *a)

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def __enter__(self):
                return self.inner.__enter__()

            def __exit__(self, *exc):
                return self.inner.__exit__(*exc)

        idx._conn = Flaky(real)
        with pytest.raises(RuntimeError):
            await orch.mv("/src", "/dst")
        idx._conn = real
        assert len(idx.get_manifests_by_path("/src")) == 4, "rolled back: nothing moved"
        assert idx.get_manifests_by_path("/dst") == []
        await orch.mv("/src", "/dst")
        assert [m.version for m in idx.get_manifests_by_path("/dst")] == [1, 2, 3, 4]
        assert idx.get_manifests_by_path("/src") == []


# =============================== reseal next to everything ===================================


@pytest.mark.asyncio
class TestResealNextToTraffic:
    async def test_a_reader_with_a_stale_manifest_follows_the_chunk(self):
        orch, idx, ad = make(sealed=True)
        data = os.urandom(900)
        await orch.put("/f", data, PP)
        stale = idx.get_manifest_by_path("/f")           # what a reader loaded before the reseal
        orch.rotate_key("mem")
        await orch.reseal()
        old_locations = {cr.location for b in stale.blocks for cr in b.chunks}
        assert not (old_locations & set(ad.store)), "the old chunks really are gone"
        assert await orch._decrypt_block(stale, stale.blocks[0], PP) == data[:900]

    async def test_reseal_while_files_are_read_written_copied_and_deleted(self):
        orch, idx, ad = make(jitter=0.004, sealed=True, seed=3)
        keep = {f"/keep{i}": os.urandom(2200) for i in range(5)}
        for p, d in keep.items():
            await orch.put(p, d, PP)
        for i in range(4):
            await orch.put(f"/doomed{i}", os.urandom(2200), PP)
        orch.rotate_key("mem")

        async def reads():
            for _ in range(6):
                for p, d in keep.items():
                    assert await orch.get(p, PP) == d
                    await asyncio.sleep(0)

        async def churn():
            await asyncio.gather(*(orch.rm(f"/doomed{i}") for i in range(4)))
            await asyncio.gather(*(orch.put(f"/new{i}", os.urandom(1500), PP) for i in range(4)))
            await orch.cp("/keep0", "/keep0-copy")

        report, *_ = await asyncio.gather(orch.reseal(concurrency=4), reads(), churn())
        assert report["failed"] == 0, report["errors"]
        await orch.recover()
        await orch.reseal()  # picks up anything written under the old key mid-way
        for p, d in keep.items():
            assert await orch.get(p, PP) == d
        assert await orch.get("/keep0-copy", PP) == keep["/keep0"]
        assert_no_leaks(idx, ad)
        from picard.envelope import envelope_key_version
        assert {envelope_key_version(bytes.fromhex(v)) for v in ad.store.values()} == {2}

    async def test_a_file_deleted_mid_reseal_leaves_no_stray_chunk(self):
        orch, idx, ad = make(jitter=0.01, sealed=True)
        for i in range(6):
            await orch.put(f"/f{i}", os.urandom(2000), PP)
        orch.rotate_key("mem")
        await asyncio.gather(orch.reseal(concurrency=2), *(orch.rm(f"/f{i}") for i in range(0, 6, 2)))
        await orch.recover()
        assert_no_leaks(idx, ad)
        for i in range(1, 6, 2):
            assert await orch.get(f"/f{i}", PP)


# =============================== recover next to live writes =================================


@pytest.mark.asyncio
class TestRecoverIsSafe:
    async def test_it_leaves_a_running_put_alone(self):
        orch, idx, ad = make()
        ad.gate = asyncio.Event()
        data = os.urandom(3000)
        task = asyncio.create_task(orch.put("/slow", data, PP))
        await asyncio.sleep(0.05)                          # the put is now blocked inside write_chunk
        result = await orch.recover(force=True)            # even forced: it is this process's own live work
        assert result["recovered"] == 0 and result["skipped_in_flight"] == 1
        ad.gate.set()
        await task
        assert await orch.get("/slow", PP) == data
        assert_no_leaks(idx, ad)

    async def test_it_does_clean_up_a_put_that_died_in_this_process(self):
        orch, idx, ad = make()
        ad.gate = asyncio.Event()
        task = asyncio.create_task(orch.put("/doomed", os.urandom(3000), PP))
        await asyncio.sleep(0.05)
        orch._active_jids.clear()                          # as if the owner were gone
        ad.gate.set()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        assert (await orch.recover())["failed_chunks"] == 0
        assert ad.store == {}

    async def test_entries_of_a_live_foreign_process_are_skipped_until_forced(self, tmp_path):
        idx = Index(tmp_path / "i.db")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        ad = SlowAdapter()
        orch = Orchestrator([ad], idx, journal=j)
        ref = await ad.write_chunk("stray")
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            jid = j.begin("put", "/x", "m-foreign")
            idx.connection.execute("UPDATE journal_entries SET owner_pid=? WHERE journal_id=?", (sleeper.pid, jid))
            idx.connection.commit()
            j.record_chunk(jid, ref.adapter_name, ref.location)
            r = await orch.recover()
            assert r["recovered"] == 0 and r["skipped_in_flight"] == 1 and ad.store
            r = await orch.recover(force=True)
            assert r["recovered"] == 1 and ad.store == {}
        finally:
            sleeper.kill()
            sleeper.wait()

    async def test_entries_of_a_dead_process_are_cleaned(self, tmp_path):
        idx = Index(tmp_path / "i.db")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        ad = SlowAdapter()
        orch = Orchestrator([ad], idx, journal=j)
        ref = await ad.write_chunk("stray")
        gone = subprocess.Popen([sys.executable, "-c", "pass"])
        gone.wait()
        jid = j.begin("put", "/x", "m-dead")
        idx.connection.execute("UPDATE journal_entries SET owner_pid=? WHERE journal_id=?", (gone.pid, jid))
        idx.connection.commit()
        j.record_chunk(jid, ref.adapter_name, ref.location)
        r = await orch.recover()
        assert r["recovered"] == 1 and ad.store == {}

    async def test_old_journal_rows_without_an_owner_are_recoverable(self, tmp_path):
        idx = Index(tmp_path / "i.db")
        j = Journal(idx.connection, write_lock=idx.write_lock)
        ad = SlowAdapter()
        orch = Orchestrator([ad], idx, journal=j)
        ref = await ad.write_chunk("stray")
        jid = j.begin("put", "/x", "m-legacy")
        idx.connection.execute("UPDATE journal_entries SET owner_pid=NULL WHERE journal_id=?", (jid,))
        idx.connection.commit()
        j.record_chunk(jid, ref.adapter_name, ref.location)
        assert (await orch.recover())["recovered"] == 1 and ad.store == {}

    async def test_old_databases_gain_the_new_columns(self, tmp_path):
        import sqlite3
        db = tmp_path / "old.db"
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE journal_entries (journal_id TEXT PRIMARY KEY, operation TEXT NOT NULL, "
                     "path TEXT NOT NULL, manifest_id TEXT, state TEXT NOT NULL DEFAULT 'pending', "
                     "created_at TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}')")
        conn.execute("INSERT INTO journal_entries VALUES ('j1','put','/x','m1','pending','2026-01-01','{}')")
        conn.commit()
        j = Journal(conn)
        (entry,) = j.get_incomplete()
        assert entry.owner_pid is None
        j.begin("put", "/y", "m2")
        assert len(j.get_incomplete()) == 2


class TestPidAlive:
    def test_own_process_and_nonsense(self):
        assert pid_alive(os.getpid()) is True
        assert pid_alive(0) is False and pid_alive(-5) is False
        assert pid_alive(2**22 + 12345) is False

    def test_a_running_child_is_alive_and_checking_does_not_hurt_it(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            for _ in range(3):
                assert pid_alive(child.pid) is True
            time.sleep(0.2)
            assert child.poll() is None, "pid_alive must never kill the process it inspects"
        finally:
            child.kill()
            child.wait()

    def test_a_finished_child_is_not_alive(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        assert pid_alive(child.pid) is False


# =============================== the encrypted index lock ====================================


OPEN_SCRIPT = textwrap.dedent('''
    import sys
    from picard.index import Index
    try:
        idx = Index(sys.argv[1], passphrase=sys.argv[2])
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc))
        sys.exit(3)
    print("opened")
    idx.close()
''')


def open_elsewhere(tmp_path, db, pw="ipp"):
    script = tmp_path / "open.py"
    script.write_text(OPEN_SCRIPT, encoding="utf-8")
    return subprocess.run([sys.executable, str(script), str(db), pw], capture_output=True, text=True, timeout=60)


class TestEncryptedIndexLock:
    def test_a_second_process_is_refused_with_a_clear_message(self, tmp_path):
        db = tmp_path / "i.db"
        idx = Index(db, passphrase="ipp")
        idx.save_manifest(Manifest(path="/x", parent_path="/"))
        try:
            r = open_elsewhere(tmp_path, db)
            assert r.returncode == 3 and "IndexInUseError" in r.stdout
            assert "another process" in r.stdout and "one process at a time" in r.stdout
        finally:
            idx.close()
        r = open_elsewhere(tmp_path, db)
        assert r.returncode == 0 and "opened" in r.stdout, r.stdout + r.stderr

    def test_closing_releases_it_and_reopening_in_the_same_process_is_fine(self, tmp_path):
        db = tmp_path / "i.db"
        a = Index(db, passphrase="ipp")
        b = Index(db, passphrase="ipp")       # same process: allowed
        a.close()
        assert "IndexInUseError" in open_elsewhere(tmp_path, db).stdout  # b still holds it
        b.close()
        assert open_elsewhere(tmp_path, db).returncode == 0

    def test_a_wrong_passphrase_does_not_leave_the_file_locked(self, tmp_path):
        db = tmp_path / "i.db"
        Index(db, passphrase="ipp").close()
        with pytest.raises(Exception):
            Index(db, passphrase="wrong")
        r = open_elsewhere(tmp_path, db)
        assert r.returncode == 0, r.stdout + r.stderr

    def test_plain_indexes_are_not_locked(self, tmp_path):
        db = tmp_path / "plain.db"
        idx = Index(db)
        idx.save_manifest(Manifest(path="/x", parent_path="/"))
        script = tmp_path / "plain.py"
        script.write_text("import sys\nfrom picard.index import Index\n"
                          "print(Index(sys.argv[1]).list_paths())\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(script), str(db)], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0 and "/x" in r.stdout
        idx.close()

    def test_memory_indexes_are_not_locked(self):
        a, b = Index(":memory:"), Index(":memory:")
        assert a.path == b.path == ":memory:"
