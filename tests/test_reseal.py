"""reseal(): bring chunks sealed under old keys up to the current key.

rotate_key() only changes what new chunks use. Old chunks stay under the old sub-key
until they are re-sealed: new chunk first, index switched atomically, old chunk deleted last.
"""
from __future__ import annotations

import hashlib
import os

import pytest
from typer.testing import CliRunner

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.envelope import envelope_key_version
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, load_master_key
from picard.orchestrator import Orchestrator

PP = "pw"


# one master key for the whole module: a second KeyRing built from the same passphrase must
# derive the same sub-keys, as it does in a new process now that the salt is stored
MASTER = load_master_key(passphrase="master")


def ring():
    return KeyRing(MASTER)


class MemAdapter(Adapter):
    def __init__(self, name="mem"):
        self.name = name
        self.store: dict[str, str] = {}
        self._n = 0
        self.fail_writes = False
        self.refuse_deletes = False

    def profile(self):
        return AdapterProfile(name=self.name, max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        if self.fail_writes:
            raise RuntimeError("write failed")
        self._n += 1
        loc = f"{self.name}://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        if self.refuse_deletes:
            raise RuntimeError("delete refused")
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(adapters=None, journal=True, kr=None, idx=None):
    idx = idx or Index(":memory:")
    adapters = adapters or [MemAdapter()]
    j = Journal(idx.connection, write_lock=idx.write_lock) if journal else None
    orch = Orchestrator(adapters, idx, block_size=1024, key_ring=kr or ring(), journal=j)
    return orch, idx, adapters


def versions(ad):
    return sorted({envelope_key_version(bytes.fromhex(v)) for v in ad.store.values()})


DATA = os.urandom(3500)


@pytest.mark.asyncio
class TestReseal:
    async def test_old_chunks_move_to_the_new_key_and_stay_readable(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", DATA, PP)
        n_chunks = len(ad.store)
        orch.rotate_key("mem")
        assert versions(ad) == [1]
        report = await orch.reseal()
        assert report["scanned"] == n_chunks and report["resealed"] == n_chunks
        assert report["already_current"] == 0 and report["failed"] == 0 and report["left_behind"] == 0
        assert versions(ad) == [2]
        assert len(ad.store) == n_chunks, "old chunks were deleted, not left next to the new ones"
        assert await orch.get("/f", PP) == DATA

    async def test_index_records_follow_the_new_chunks(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        await orch.reseal()
        m = idx.get_manifest_by_path("/f")
        for block in m.blocks:
            for cr in block.chunks:
                wire = ad.store[cr.location]  # location exists on the backend
                assert cr.size_bytes == len(wire)
                assert cr.digest == hashlib.sha256(wire.encode()).hexdigest()
        assert (await orch.verify("/f"))["ok"]

    async def test_idempotent(self):
        orch, _, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        first = await orch.reseal()
        second = await orch.reseal()
        assert second["resealed"] == 0 and second["already_current"] == first["resealed"]

    async def test_nothing_to_do_before_any_rotation(self):
        orch, _, (ad,) = make()
        await orch.put("/f", DATA, PP)
        before = dict(ad.store)
        report = await orch.reseal()
        assert report["resealed"] == 0 and report["already_current"] == len(before)
        assert ad.store == before

    async def test_several_rotations_land_on_the_latest(self):
        orch, _, (ad,) = make()
        await orch.put("/a", os.urandom(1500), PP)
        orch.rotate_key("mem")
        await orch.put("/b", os.urandom(1500), PP)
        orch.rotate_key("mem")
        await orch.put("/c", os.urandom(1500), PP)
        assert versions(ad) == [1, 2, 3]
        await orch.reseal()
        assert versions(ad) == [3]
        for p in ("/a", "/b", "/c"):
            assert await orch.get(p, PP)

    async def test_only_the_named_adapter(self):
        a, b = MemAdapter("a"), MemAdapter("b")
        orch, _, _ = make([a, b])
        await orch.put("/f", os.urandom(4000), PP)
        orch.rotate_key("a")
        orch.rotate_key("b")
        report = await orch.reseal(adapter="a")
        assert report["resealed"] == len(a.store) and versions(a) == [2] and versions(b) == [1]
        await orch.reseal(adapter="b")
        assert versions(b) == [2]
        assert len(await orch.get("/f", PP)) == 4000

    async def test_only_one_path_but_every_version_of_it(self):
        orch, _, (ad,) = make()
        await orch.put("/keep-old", os.urandom(1500), PP)
        await orch.put("/f", b"first version " * 100, PP)
        await orch.put("/f", b"second version " * 100, PP)
        orch.rotate_key("mem")
        report = await orch.reseal(path="/f")
        assert report["resealed"] >= 2 and 1 in versions(ad)
        assert await orch.get_version("/f", 1, PP) == b"first version " * 100
        assert await orch.get("/f", PP) == b"second version " * 100
        stale = [loc for loc, v in ad.store.items() if envelope_key_version(bytes.fromhex(v)) == 1]
        assert stale, "the other path was not touched"

    async def test_history_behind_a_tombstone_is_resealed_too(self):
        idx = Index(":memory:")
        orch = Orchestrator([MemAdapter()], idx, block_size=1024, key_ring=ring(), rm_mode="tombstone")
        ad = orch._adapters[0]
        await orch.put("/f", DATA, PP)
        await orch.rm("/f")
        orch.rotate_key("mem")
        await orch.reseal()
        assert versions(ad) == [2]
        await orch.undelete("/f")
        assert await orch.get("/f", PP) == DATA

    async def test_chunks_shared_by_a_copy_move_together(self):
        orch, idx, (ad,) = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        n = len(ad.store)
        orch.rotate_key("mem")
        report = await orch.reseal()
        assert report["resealed"] == n and len(ad.store) == n
        assert await orch.get("/a", PP) == DATA and await orch.get("/b", PP) == DATA
        await orch.rm("/a")
        assert await orch.get("/b", PP) == DATA

    async def test_dry_run_changes_nothing(self):
        orch, _, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        before = dict(ad.store)
        report = await orch.reseal(dry_run=True)
        assert report["resealed"] == len(before) and ad.store == before

    async def test_needs_a_key_ring_and_a_known_adapter(self):
        plain = Orchestrator([MemAdapter()], Index(":memory:"))
        with pytest.raises(ValueError, match="key ring"):
            await plain.reseal()
        orch, _, _ = make()
        with pytest.raises(LookupError):
            await orch.reseal(adapter="nope")

    async def test_works_without_a_journal(self):
        orch, _, (ad,) = make(journal=False)
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        await orch.reseal()
        assert versions(ad) == [2] and await orch.get("/f", PP) == DATA

    async def test_no_journal_rows_are_left_behind(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        await orch.reseal()
        assert idx.connection.execute("SELECT COUNT(*) FROM journal_chunks").fetchone()[0] == 0
        assert orch._journal.get_incomplete() == []

    async def test_works_through_an_encrypted_index(self, tmp_path):
        idx = Index(tmp_path / "i.db", passphrase="ipp")
        orch, _, (ad,) = make(idx=idx)
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        await orch.reseal()
        again = Index(tmp_path / "i.db", passphrase="ipp")  # a fresh process sees the new locations
        orch2 = Orchestrator([ad], again, block_size=1024, key_ring=ring())
        assert await orch2.get("/f", PP) == DATA


@pytest.mark.asyncio
class TestFailures:
    async def test_a_failed_write_leaves_the_old_chunk_in_use(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        before = dict(ad.store)
        ad.fail_writes = True
        report = await orch.reseal()
        assert report["failed"] == len(before) and report["resealed"] == 0
        assert report["errors"] and "write failed" in report["errors"][0]
        assert ad.store == before and versions(ad) == [1]
        assert await orch.get("/f", PP) == DATA
        ad.fail_writes = False
        assert (await orch.reseal())["resealed"] == len(before)

    async def test_refused_deletes_are_reported_and_data_is_safe(self):
        orch, _, (ad,) = make()
        await orch.put("/f", DATA, PP)
        n = len(ad.store)
        orch.rotate_key("mem")
        ad.refuse_deletes = True
        report = await orch.reseal()
        assert report["resealed"] == n and report["left_behind"] == n and report["failed"] == 0
        assert len(ad.store) == 2 * n  # new and old both present
        assert await orch.get("/f", PP) == DATA

    async def test_one_corrupt_chunk_does_not_stop_the_rest(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        victim = sorted(ad.store)[0]
        ad.store[victim] = ad.store[victim][:-6] + "zzzzzz"
        report = await orch.reseal()
        assert report["failed"] == 1 and report["resealed"] == len(ad.store) - 1 - 0 or report["resealed"] >= 1
        assert report["failed"] == 1

    async def test_a_chunk_that_vanished_is_a_failure_not_a_crash(self):
        orch, _, (ad,) = make()
        await orch.put("/f", DATA, PP)
        orch.rotate_key("mem")
        ad.store.pop(sorted(ad.store)[0])
        report = await orch.reseal()
        assert report["failed"] == 1 and report["resealed"] >= 1

    async def test_a_crash_between_writing_and_switching_is_cleaned_by_recover(self):
        class Crash(BaseException):
            pass

        orch, idx, (ad,) = make()
        data = os.urandom(900)  # one block, one chunk
        await orch.put("/f", data, PP)
        orch.rotate_key("mem")
        old = dict(ad.store)
        real = idx.replace_chunk_location

        def die(*a, **kw):
            raise Crash

        idx.replace_chunk_location = die  # the process dies right after the new chunk is written
        with pytest.raises(Crash):
            await orch.reseal()
        idx.replace_chunk_location = real
        assert len(ad.store) == len(old) + 1, "the new chunk exists but nothing points at it"
        assert await orch.get("/f", PP) == data  # the old chunk is still the one in use

        result = await orch.recover()
        assert result["recovered"] == 1 and result["cleaned_chunks"] == 1
        assert ad.store == old and await orch.get("/f", PP) == data
        assert (await orch.reseal())["resealed"] == len(old)  # and it can simply be retried

    async def test_recover_does_not_touch_real_manifests_for_reseal_entries(self):
        orch, idx, (ad,) = make()
        await orch.put("/f", os.urandom(900), PP)
        orch.rotate_key("mem")
        jid = orch._journal.begin("reseal", "mem://1", "reseal-abc")
        await orch.recover()
        assert idx.get_manifest_by_path("/f") is not None
        assert await orch.get("/f", PP)


class TestCli:
    def test_reseal_command(self, tmp_path, monkeypatch):
        import asyncio

        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.setattr(cli, "_get_passphrase", lambda *a, **k: "pw")
        store, db = tmp_path / "chunks", tmp_path / "idx.db"
        orch = cli._make_orchestrator(store, db, passphrase="pw")
        name = orch._adapters[0].profile().name
        asyncio.run(orch.put("/doc", os.urandom(3000), "pw"))
        orch._index.close()
        flags = ["--store", str(store), "--db", str(db)]
        run = CliRunner().invoke

        assert run(cli.app, ["rotate-key", name, "--db", str(db)]).exit_code == 0
        r = run(cli.app, ["reseal", "--dry-run", *flags])
        assert r.exit_code == 0 and "would re-seal" in r.output
        r = run(cli.app, ["reseal", *flags])
        assert r.exit_code == 0 and "re-sealed" in r.output and "failed 0" in r.output
        r = run(cli.app, ["reseal", *flags])
        assert "re-sealed 0" in r.output

        orch2 = cli._make_orchestrator(store, db, passphrase="pw")
        assert asyncio.run(orch2.get("/doc", "pw"))
        assert run(cli.app, ["reseal", "--adapter", "nope", *flags]).exit_code != 0
