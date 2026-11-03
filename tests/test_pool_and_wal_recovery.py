"""RAID pools and encrypted indexes after a hard kill.

A pool's pieces are not envelopes, so listing a member by tag used to find nothing, and an
encrypted index loses the chunk records made since its last flush. Pool pieces now carry the
tag of the chunk they belong to, and every chunk record is also appended to an encrypted log
next to the index (<index>.wal), which recover() restores.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time

import pytest

from picard.adapters.filesystem import FilesystemAdapter
from picard.adapters.memory import MemoryAdapter
from picard.chunker import chunkify
from picard.envelope import seal, wire_tag
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, derive_correlation_tag, load_master_key
from picard.orchestrator import Orchestrator
from picard.raid import RaidLevel, RaidPool

PP = "pw"
SALT = bytes(range(16))
MASTER = load_master_key(passphrase="master", salt=SALT)

LEVELS = [
    (RaidLevel.RAID0, 3, {}),
    (RaidLevel.RAID1, 3, {}),
    (RaidLevel.RAID5, 4, {}),
    (RaidLevel.RAID10, 4, {}),
    (RaidLevel.ERASURE, 4, {"erasure_k": 2, "erasure_m": 4}),
]
IDS = [lv.value for lv, _, _ in LEVELS]


def make_pool(level, n, extra):
    members = [MemoryAdapter(name=f"m{i}", max_chunk_bytes=4096) for i in range(n)]
    return RaidPool(members, level, **extra), members


def build(pool):
    idx = Index(":memory:")
    orch = Orchestrator([pool], idx, block_size=1024, key_ring=KeyRing(MASTER),
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    return orch, idx


def sealed_for(orch, pool, manifest_id, payload=b"data"):
    name = pool.profile().name
    chunk = chunkify(payload, manifest_id, 0, 100)[0]
    return seal(chunk.encode(), orch._key_ring.current_sub_key(name), manifest_id).hex()


def pieces(members):
    return sum(len(m.store) for m in members)


class TestWireTag:
    def test_envelope_group_and_shard_prefix_all_carry_the_tag(self):
        wire = seal("PCHK:1:m:0:0:1:AA", KeyRing(MASTER).current_sub_key("x"), "m").hex()
        tag = wire_tag(wire)
        assert tag and len(tag) == 16
        assert wire_tag(f"T{tag}:AAAA") == tag
        wrapped = chunkify(b"x", f"__t{tag}_abc", 0, 100)[0].encode()
        assert wire_tag(wrapped) == tag

    def test_ordinary_strings_have_none(self):
        assert wire_tag(chunkify(b"x", "plain-manifest", 0, 100)[0].encode()) is None
        assert wire_tag("AAAA") is None
        assert wire_tag("") is None
        assert wire_tag("Tnothex0000000000:AA") is None


@pytest.mark.asyncio
@pytest.mark.parametrize("level,n,extra", LEVELS, ids=IDS)
class TestPoolRecovery:
    async def test_pieces_of_a_killed_put_are_found_and_removed(self, level, n, extra):
        pool, members = make_pool(level, n, extra)
        orch, idx = build(pool)
        await orch.put("/keep", b"keep me " * 300, PP)
        live = pieces(members)
        orch._journal.begin("put", "/dead", "m-killed")
        await pool.write_chunk(sealed_for(orch, pool, "m-killed", b"one"))   # landed, never logged
        await pool.write_chunk(sealed_for(orch, pool, "m-killed", b"two"))
        assert pieces(members) > live
        r = await orch.recover()
        assert r["recovered"] == 1 and r["failed_chunks"] == 0
        assert pieces(members) == live, "every piece of the dead put is gone, the live file's are not"
        assert await orch.get("/keep", PP) == b"keep me " * 300

    async def test_gc_removes_a_stray_piece_and_keeps_every_live_one(self, level, n, extra):
        pool, members = make_pool(level, n, extra)
        orch, idx = build(pool)
        await orch.put("/keep", b"k" * 3000, PP)
        live = pieces(members)
        await pool.write_chunk(sealed_for(orch, pool, "ghost"))
        stray = pieces(members) - live
        assert stray >= 1
        for m in members:
            for loc in m.store:
                m.written[loc] = time.time() - 7200
        dry = await orch.gc()
        assert dry["unreferenced"] == stray and dry["deleted"] == 0
        done = await orch.gc(dry_run=False)
        assert done["deleted"] == stray and done["failed"] == 0
        assert pieces(members) == live
        assert await orch.get("/keep", PP) == b"k" * 3000
        assert (await orch.gc(dry_run=False))["unreferenced"] == 0


@pytest.mark.asyncio
async def test_erasure_reads_both_prefixed_and_old_unprefixed_shards():
    pool, members = make_pool(RaidLevel.ERASURE, 4, {"erasure_k": 2, "erasure_m": 4})
    orch, _ = build(pool)
    wire = sealed_for(orch, pool, "m1")
    ref = await pool.write_chunk(wire)
    assert any(s.startswith("T") and s[17] == ":" for m in members for s in m.store.values())
    assert await pool.read_chunk(ref) == wire
    plain = chunkify(b"old", "m2", 0, 100)[0].encode()
    ref2 = await pool.write_chunk(plain)
    assert await pool.read_chunk(ref2) == plain


# --- the chunk log of an encrypted index --------------------------------------------------------


def enc_index(tmp_path):
    return Index(tmp_path / "index.db", passphrase="idx-pass")


class TestChunkLog:
    def test_records_round_trip_and_are_not_readable_on_disk(self, tmp_path):
        idx = enc_index(tmp_path)
        idx.wal_append("j1", "fs", "/secret/location/one")
        idx.wal_append("j1", "fs", "/secret/location/two")
        assert idx.wal_read() == [("j1", "fs", "/secret/location/one"), ("j1", "fs", "/secret/location/two")]
        raw = (tmp_path / "index.db.wal").read_bytes()
        assert b"secret" not in raw and b"j1" not in raw
        idx.close()

    def test_a_plain_or_memory_index_makes_no_log(self, tmp_path):
        for idx in (Index(":memory:"), Index(tmp_path / "plain.db")):
            idx.wal_append("j", "a", "b")
            assert idx.wal_read() == []
        assert not list(tmp_path.glob("*.wal"))

    def test_a_flush_drops_what_its_snapshot_holds_and_keeps_later_records(self, tmp_path):
        idx = enc_index(tmp_path)
        idx.wal_append("j1", "fs", "before")
        idx.flush()
        assert idx.wal_read() == [], "the snapshot has it now (and the file is gone)"
        assert not (tmp_path / "index.db.wal").exists()
        idx.wal_append("j1", "fs", "after-1")
        idx.flush()
        idx.wal_append("j1", "fs", "after-2")
        assert idx.wal_read() == [("j1", "fs", "after-2")]
        idx.close()

    def test_a_new_process_sees_what_the_last_one_left_and_does_not_trim_it(self, tmp_path):
        a = enc_index(tmp_path)
        a.wal_append("jdead", "fs", "left-behind")
        a._wal_f.close()      # simulate the kill: no close(), no final flush, handle just gone
        a._wal_f = None
        # a fresh Index on the same file needs the lock released; release it as the OS would
        from picard import filelock
        filelock.release(a._lock_path)
        b = enc_index(tmp_path)
        assert b.wal_read() == [("jdead", "fs", "left-behind")]
        b.wal_append("jnew", "fs", "mine")
        b.flush()                          # trims only b's own record
        assert b.wal_read() == [("jdead", "fs", "left-behind")]
        b.wal_consume()
        assert b.wal_read() == []
        b.close()

    def test_a_torn_last_record_is_ignored(self, tmp_path):
        idx = enc_index(tmp_path)
        idx.wal_append("j", "a", "one")
        idx.wal_append("j", "a", "two")
        idx._wal_f.flush()
        path = tmp_path / "index.db.wal"
        path.write_bytes(path.read_bytes()[:-5])
        assert idx.wal_read() == [("j", "a", "one")]
        idx.close()

    def test_wrong_passphrase_cannot_read_it(self, tmp_path):
        idx = enc_index(tmp_path)
        idx.wal_append("j", "a", "one")
        idx._wal_f.close()
        idx._wal_f = None
        from picard import filelock
        filelock.release(idx._lock_path)
        other = Index.__new__(Index)
        other._db_path, other._passphrase = str(tmp_path / "index.db"), "wrong"
        other._encrypted, other._wal_f, other._wal_cipher, other._wal_floor = True, None, None, None
        import threading
        other._write_lock = threading.RLock()
        assert other.wal_read() == []


UNLISTABLE_KILL = textwrap.dedent('''
    import asyncio, os, sys
    from pathlib import Path
    import picard.orchestrator as o
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.index import Index
    from picard.journal import Journal
    from picard.orchestrator import Orchestrator

    o._JOURNAL_FLUSH_INTERVAL = 1e9      # the index is never written again after the put begins
    root = Path(sys.argv[1])

    class Blind(FilesystemAdapter):
        """A backend that can neither list by manifest id nor by tag."""
        n = 0
        async def list_chunks(self, manifest_id):
            return []
        async def list_sealed(self, tags):
            return []
        async def iter_chunks(self):
            return []
        async def write_chunk(self, s):
            ref = await super().write_chunk(s)
            Blind.n += 1
            if Blind.n == 5:
                os._exit(1)
            return ref

    async def main():
        idx = Index(root / "index.db", passphrase="idx-pass")
        orch = Orchestrator([Blind(root / "chunks")], idx, block_size=1024,
                            journal=Journal(idx.connection, write_lock=idx.write_lock))
        await orch.put("/big", os.urandom(20000), "pw")

    asyncio.run(main())
''')


@pytest.mark.asyncio
async def test_a_hard_kill_with_an_encrypted_index_and_a_blind_backend_leaves_nothing(tmp_path):
    script = tmp_path / "kill.py"
    script.write_text(UNLISTABLE_KILL, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(script), str(tmp_path)],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1, proc.stderr
    assert len(list((tmp_path / "chunks").rglob("*.pchk"))) == 5
    assert (tmp_path / "index.db.wal").exists()

    class Blind(FilesystemAdapter):
        async def list_chunks(self, manifest_id):
            return []

        async def list_sealed(self, tags):
            return []

    idx = Index(tmp_path / "index.db", passphrase="idx-pass")
    orch = Orchestrator([Blind(tmp_path / "chunks")], idx, block_size=1024,
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    r = await orch.recover()
    assert r["recovered"] == 1
    # The index never saw these four (nothing was flushed after the put began); the log did. Without
    # it this is 0. The fifth landed an instant before the kill, before anything could record it,
    # and this backend cannot list: that is what gc is for.
    assert r["cleaned_chunks"] == 4
    assert len(list((tmp_path / "chunks").rglob("*.pchk"))) == 1
    assert not (tmp_path / "index.db.wal").exists(), "consumed once its records were acted on"
    swept = await Orchestrator([FilesystemAdapter(tmp_path / "chunks")], idx).gc(
        min_age=0, dry_run=False, allow_empty_index=True)
    assert swept["deleted"] == 1
    assert list((tmp_path / "chunks").rglob("*.pchk")) == []
    idx.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("level,n,extra", [LEVELS[2], LEVELS[4]], ids=["raid5", "erasure"])
async def test_filesystem_members_file_pool_pieces_by_tag_and_recover_finds_them(tmp_path, level, n, extra):
    members = [FilesystemAdapter(tmp_path / f"d{i}") for i in range(n)]
    pool = RaidPool(members, level, **extra)
    idx = Index(":memory:")
    orch = Orchestrator([pool], idx, block_size=1024, key_ring=KeyRing(MASTER),
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    orch._journal.begin("put", "/dead", "m-killed")
    await pool.write_chunk(sealed_for(orch, pool, "m-killed"))
    files = [p for i in range(n) for p in (tmp_path / f"d{i}").rglob("*.pchk")]
    assert files and all("_sealed" in p.parts for p in files)
    r = await orch.recover()
    assert r["recovered"] == 1
    assert [p for i in range(n) for p in (tmp_path / f"d{i}").rglob("*.pchk")] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("level,n,extra", [LEVELS[1], LEVELS[2], LEVELS[4]], ids=["raid1", "raid5", "erasure"])
async def test_members_of_one_type_are_told_apart_so_reads_and_deletes_reach_the_right_one(tmp_path, level, n, extra):
    """Every filesystem adapter reports the name "filesystem"; a pool of them used to send a
    read or delete for one directory to the last one, which refused the path."""
    members = [FilesystemAdapter(tmp_path / f"d{i}") for i in range(n)]
    pool = RaidPool(members, level, **extra)
    idx = Index(":memory:")
    orch = Orchestrator([pool], idx, block_size=1024, key_ring=KeyRing(MASTER),
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    await orch.put("/f", b"payload " * 500, PP)
    assert await orch.get("/f", PP) == b"payload " * 500
    names = {c.adapter_name for c in idx.get_manifest_by_path("/f").blocks[0].chunks}
    assert names == {pool.profile().name}
    assert len({r for i in range(n) for r in [str(p) for p in (tmp_path / f"d{i}").rglob("*.pchk")]}) > 1
    await orch.rm("/f")
    assert [p for i in range(n) for p in (tmp_path / f"d{i}").rglob("*.pchk")] == [], "deletes reached every member"
