"""Sealed chunks after a hard kill, and gc() as the backstop.

A sealed chunk has no manifest id in clear, so list_chunks(manifest_id) cannot find it. A put
that dies between a chunk landing and the journal logging it used to leave that chunk behind for
good. Its correlation tag is derived from the manifest id and the keys, so recover() recomputes the
tags and asks adapters for them (list_sealed). gc() sweeps whatever is still unreferenced.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from picard.adapters.filesystem import FilesystemAdapter
from picard.adapters.memory import MemoryAdapter
from picard.chunker import chunkify
from picard.envelope import seal
from picard.index import Index
from picard.journal import Journal
from picard.keys import KeyRing, load_master_key
from picard.orchestrator import Orchestrator

PP = "pw"
SALT = bytes(range(16))
MASTER = load_master_key(passphrase="master", salt=SALT)


def build(adapters, index=None, ring=None):
    idx = index or Index(":memory:")
    orch = Orchestrator(
        adapters, idx, block_size=1024, key_ring=ring or KeyRing(MASTER),
        journal=Journal(idx.connection, write_lock=idx.write_lock),
    )
    return orch, idx


def sealed(ring, adapter_name, manifest_id, payload=b"data", version=None):
    sub = ring.get_sub_key(adapter_name, version) if version else ring.current_sub_key(adapter_name)
    chunk = chunkify(payload, manifest_id, 0, 100)[0]
    return seal(chunk.encode(), sub, manifest_id).hex()


class TestListSealed:
    async def test_tag_directory_layout_and_lookup(self, tmp_path):
        ring = KeyRing(MASTER)
        fs = FilesystemAdapter(tmp_path / "c")
        wire_a = sealed(ring, "filesystem", "mid-a")
        wire_b = sealed(ring, "filesystem", "mid-b")
        ref_a = await fs.write_chunk(wire_a)
        await fs.write_chunk(wire_b)
        from picard.keys import derive_correlation_tag
        tag_a = derive_correlation_tag(ring.current_sub_key("filesystem"), "mid-a").hex()
        assert Path(ref_a.location).parent.name == tag_a
        assert Path(ref_a.location).parent.parent.name == "_sealed"
        found = await fs.list_sealed([tag_a])
        assert [r.location for r in found] == [ref_a.location]
        assert await fs.list_sealed(["0" * 16]) == []
        assert await fs.read_chunk(ref_a) == wire_a

    async def test_legacy_flat_sealed_files_are_still_found(self, tmp_path):
        ring = KeyRing(MASTER)
        fs = FilesystemAdapter(tmp_path / "c")
        wire = sealed(ring, "filesystem", "mid-old")
        flat = tmp_path / "c" / "_sealed"
        flat.mkdir(parents=True)
        (flat / ("a" * 40 + ".pchk")).write_text(wire, encoding="utf-8")
        from picard.keys import derive_correlation_tag
        tag = derive_correlation_tag(ring.current_sub_key("filesystem"), "mid-old").hex()
        assert len(await fs.list_sealed([tag])) == 1

    async def test_plain_chunks_keep_their_manifest_directory(self, tmp_path):
        fs = FilesystemAdapter(tmp_path / "c")
        ref = await fs.write_chunk(chunkify(b"x", "mid-plain", 0, 100)[0].encode())
        assert Path(ref.location).parent.name == "mid-plain"
        assert await fs.list_sealed(["0" * 16]) == []

    async def test_default_adapter_finds_nothing(self):
        from picard.adapters.base import Adapter
        class Bare(MemoryAdapter):
            list_sealed = Adapter.list_sealed
            iter_chunks = Adapter.iter_chunks
        assert await Bare().list_sealed(["a" * 16]) == []
        assert await Bare().iter_chunks() == []


class TestRecoverFindsSealedChunks:
    async def test_chunk_that_landed_but_was_never_logged_is_removed(self):
        ad = MemoryAdapter()
        orch, idx = build([ad])
        ring = orch._key_ring
        jid = orch._journal.begin("put", "/f", "m-killed")
        logged = await ad.write_chunk(sealed(ring, "memory", "m-killed", b"one"))
        orch._journal.record_chunk(jid, logged.adapter_name, logged.location)
        await ad.write_chunk(sealed(ring, "memory", "m-killed", b"two"))  # landed, never logged
        other = await ad.write_chunk(sealed(ring, "memory", "someone-else"))
        r = await orch.recover()
        assert r["recovered"] == 1 and r["cleaned_chunks"] == 2
        assert list(ad.store) == [other.location], "only the dead put's chunks go"

    async def test_found_under_an_older_key_version_after_rotation(self):
        ad = MemoryAdapter()
        orch, idx = build([ad])
        ring = orch._key_ring
        jid = orch._journal.begin("put", "/f", "m-old")
        await ad.write_chunk(sealed(ring, "memory", "m-old", version=1))
        rotated = orch.rotate_key("memory")
        if asyncio.iscoroutine(rotated):
            await rotated
        assert ring.current_version("memory") == 2
        r = await orch.recover()
        assert r["recovered"] == 1 and r["cleaned_chunks"] == 1
        assert ad.store == {}

    async def test_store_without_a_key_ring_is_unaffected(self):
        ad = MemoryAdapter()
        idx = Index(":memory:")
        orch = Orchestrator([ad], idx, journal=Journal(idx.connection, write_lock=idx.write_lock))
        jid = orch._journal.begin("put", "/f", "m1")
        ref = await ad.write_chunk(chunkify(b"x", "m1", 0, 100)[0].encode())
        orch._journal.record_chunk(jid, ref.adapter_name, ref.location)
        assert (await orch.recover())["cleaned_chunks"] == 1

    async def test_adapter_whose_list_sealed_raises_does_not_block_recovery(self):
        class Broken(MemoryAdapter):
            async def list_sealed(self, tags):
                raise RuntimeError("no")
        ad = Broken()
        orch, idx = build([ad])
        jid = orch._journal.begin("put", "/f", "m1")
        ref = await ad.write_chunk(sealed(orch._key_ring, "memory", "m1"))
        orch._journal.record_chunk(jid, ref.adapter_name, ref.location)
        assert (await orch.recover())["cleaned_chunks"] == 1


KILL_SCRIPT = textwrap.dedent('''
    import asyncio, os, sys
    from pathlib import Path
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.index import Index
    from picard.journal import Journal
    from picard.keys import KeyRing, load_master_key
    from picard.orchestrator import Orchestrator

    root = Path(sys.argv[1])

    class Dying(FilesystemAdapter):
        n = 0
        async def write_chunk(self, s):
            ref = await super().write_chunk(s)
            Dying.n += 1
            if Dying.n == 5:
                os._exit(1)          # the chunk is on disk, the journal never hears of it
            return ref

    async def main():
        idx = Index(root / "index.db")
        orch = Orchestrator([Dying(root / "chunks")], idx, block_size=1024,
                            key_ring=KeyRing(load_master_key(passphrase="master", salt=bytes(range(16)))),
                            journal=Journal(idx.connection, write_lock=idx.write_lock))
        await orch.put("/big", os.urandom(20000), "pw")

    asyncio.run(main())
''')


async def test_a_hard_kill_with_sealed_chunks_leaves_nothing_behind(tmp_path):
    script = tmp_path / "kill.py"
    script.write_text(KILL_SCRIPT, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(script), str(tmp_path)],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1, proc.stderr
    files = [p for p in (tmp_path / "chunks").rglob("*.pchk")]
    assert len(files) == 5 and all("_sealed" in p.parts for p in files), "sealed chunks, 5 on disk"

    idx = Index(tmp_path / "index.db")
    orch = Orchestrator([FilesystemAdapter(tmp_path / "chunks")], idx, block_size=1024,
                        key_ring=KeyRing(load_master_key(passphrase="master", salt=SALT)),
                        journal=Journal(idx.connection, write_lock=idx.write_lock))
    assert idx.list_paths() == []
    r = await orch.recover()
    assert r["recovered"] == 1
    assert r["cleaned_chunks"] == 5, "the fifth landed an instant before the kill and was never logged"
    assert [p for p in (tmp_path / "chunks").rglob("*.pchk")] == []


class TestGc:
    async def put_and_strand(self, ad):
        orch, idx = build([ad])
        await orch.put("/keep", b"keep me " * 200, PP)
        stray = await ad.write_chunk(sealed(orch._key_ring, "memory", "ghost"))
        ad.written[stray.location] = time.time() - 7200
        return orch, idx, stray

    async def test_dry_run_is_the_default_and_changes_nothing(self):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        n = len(ad.store)
        r = await orch.gc()
        assert r["dry_run"] is True and r["unreferenced"] == 1 and r["deleted"] == 0
        assert r["candidates"] == [f"memory:{stray.location}"]
        assert len(ad.store) == n

    async def test_deletes_only_the_unreferenced_old_chunk(self):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        n = len(ad.store)
        r = await orch.gc(dry_run=False)
        assert r["deleted"] == 1 and r["failed"] == 0
        assert stray.location not in ad.store and len(ad.store) == n - 1
        assert await orch.get("/keep", PP) == b"keep me " * 200
        assert (await orch.gc(dry_run=False))["unreferenced"] == 0

    async def test_a_young_chunk_may_be_a_write_in_flight(self):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        ad.written[stray.location] = time.time()
        r = await orch.gc(dry_run=False)
        assert r["too_new"] == 1 and r["deleted"] == 0 and stray.location in ad.store
        assert (await orch.gc(dry_run=False, min_age=0))["deleted"] == 1

    async def test_a_chunk_without_a_known_age_is_never_judged(self):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        del ad.written[stray.location]
        r = await orch.gc(dry_run=False, min_age=0)
        assert r["too_new"] == 1 and stray.location in ad.store

    async def test_chunks_of_a_running_put_are_protected(self, monkeypatch):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        jid = orch._journal.begin("put", "/running", "ghost")
        orch._journal.record_chunk(jid, "memory", stray.location)
        monkeypatch.setattr(orch, "_recoverable", lambda entry, force: False)
        r = await orch.gc(dry_run=False)
        assert r["protected"] == 1 and r["deleted"] == 0 and stray.location in ad.store

    async def test_an_empty_index_is_refused(self):
        ad = MemoryAdapter()
        orch, idx = build([ad])
        stray = await ad.write_chunk(sealed(orch._key_ring, "memory", "ghost"))
        ad.written[stray.location] = 0
        with pytest.raises(ValueError, match="no files"):
            await orch.gc(dry_run=False)
        assert stray.location in ad.store
        assert (await orch.gc(dry_run=False, allow_empty_index=True))["deleted"] == 1

    async def test_tombstoned_files_still_count_as_references(self):
        ad = MemoryAdapter()
        orch, idx, stray = await self.put_and_strand(ad)
        orch.configure(rm_mode="tombstone")
        await orch.rm("/keep")
        r = await orch.gc(dry_run=False)
        assert r["deleted"] == 1, "only the stray; the deleted file's chunks are kept for undelete"
        await orch.undelete("/keep")
        assert await orch.get("/keep", PP) == b"keep me " * 200

    async def test_unknown_adapter_and_adapter_scope(self):
        a, b = MemoryAdapter(name="a"), MemoryAdapter(name="b")
        orch, idx = build([a, b])
        await orch.put("/f", b"x" * 100, PP)
        sa = await a.write_chunk(sealed(orch._key_ring, "a", "ghost"))
        sb = await b.write_chunk(sealed(orch._key_ring, "b", "ghost"))
        a.written[sa.location] = b.written[sb.location] = 0
        with pytest.raises(KeyError):
            await orch.gc(adapter="nope")
        assert (await orch.gc(dry_run=False, adapter="a"))["deleted"] == 1
        assert sb.location in b.store

    async def test_adapter_that_cannot_enumerate_is_reported_not_swept(self):
        class Opaque(MemoryAdapter):
            async def iter_chunks(self):
                raise NotImplementedError
        ad = Opaque()
        orch, idx = build([ad])
        await orch.put("/f", b"x" * 100, PP)
        r = await orch.gc(dry_run=False)
        assert r["skipped_adapters"] == ["memory"] and r["scanned"] == 0

    async def test_filesystem_adapter_end_to_end(self, tmp_path):
        fs = FilesystemAdapter(tmp_path / "c")
        orch, idx = build([fs])
        await orch.put("/keep", b"k" * 3000, PP)
        stray = await fs.write_chunk(sealed(orch._key_ring, "filesystem", "ghost"))
        old = time.time() - 7200
        os.utime(stray.location, (old, old))
        r = await orch.gc(dry_run=False)
        assert r["deleted"] == 1 and not Path(stray.location).exists()
        assert await orch.get("/keep", PP) == b"k" * 3000


class TestSurfaces:
    def test_cli_reports_then_deletes(self, tmp_path, monkeypatch):
        import concurrent.futures

        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        flags = ["--store", str(tmp_path / "s"), "--db", str(tmp_path / "i.db")]
        src = tmp_path / "f.txt"
        src.write_bytes(b"hello " * 100)
        stray = tmp_path / "s" / "ghost" / "b0_c0.pchk"

        def run(*args):
            return CliRunner().invoke(cli.app, [*args, *flags])

        def drive():
            out = {"put": run("put", str(src), "--as", "/f.txt")}
            out["clean"] = run("gc")
            stray.parent.mkdir(parents=True)
            stray.write_text(chunkify(b"x", "ghost", 0, 100)[0].encode(), encoding="utf-8")
            old = time.time() - 7200
            os.utime(stray, (old, old))
            out["report"] = run("gc")
            out["still_there"] = stray.exists()
            out["delete"] = run("gc", "--delete")
            out["get"] = run("get", "/f.txt", "--out", str(tmp_path / "out.txt"))
            return out

        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            out = pool.submit(drive).result()
        assert out["put"].exit_code == 0, out["put"].output
        assert out["clean"].exit_code == 0 and "0 unreferenced" in out["clean"].output, out["clean"].output
        assert "1 unreferenced" in out["report"].output and "Nothing deleted" in out["report"].output
        assert out["still_there"] is True
        assert out["delete"].exit_code == 0 and "Deleted 1" in out["delete"].output, out["delete"].output
        assert not stray.exists()
        assert out["get"].exit_code == 0 and (tmp_path / "out.txt").read_bytes() == b"hello " * 100

    def test_mcp_tool_is_registered_and_counts_as_mutating(self):
        import picard.mcp_server as mod
        assert "picard_gc" in mod.MUTATING_TOOLS
        names = {t.name for t in asyncio.run(mod.list_tools())} if hasattr(mod, "list_tools") else set()
        assert not names or "picard_gc" in names
