"""The key ring must give the same keys in every process, and work with the filesystem store.

Both failed on the code this project started from: load_master_key picked a random salt per
run, so chunks sealed by one `picard put` were unreadable to the next command, and the
default filesystem adapter refused a sealed (non-PCHK) chunk outright.
"""
from __future__ import annotations

import asyncio
import os

import pytest
from typer.testing import CliRunner

from picard.adapters.base import StoredChunkRef
from picard.adapters.filesystem import FilesystemAdapter
from picard.chunker import Chunk
from picard.index import Index
from picard.keys import KeyRing, load_master_key, open_key_ring
from picard.orchestrator import Orchestrator

PP = "pw"


def run(coro):
    return asyncio.run(coro)


class TestFilesystemAdapterAcceptsSealedChunks:
    def test_sealed_chunk_roundtrip(self, tmp_path):
        ad = FilesystemAdapter(tmp_path)
        wire = os.urandom(200).hex()
        ref = run(ad.write_chunk(wire))
        assert "_sealed" in ref.location
        assert run(ad.read_chunk(ref)) == wire
        assert run(ad.delete_chunk(ref)) is True
        assert run(ad.delete_chunk(ref)) is False

    def test_pchk_chunks_are_filed_as_before(self, tmp_path):
        ad = FilesystemAdapter(tmp_path)
        enc = Chunk(1, "m1", 2, 3, 4, b"x").encode()
        ref = run(ad.write_chunk(enc))
        assert ref.location.endswith("b2_c3.pchk") and "m1" in ref.location
        assert [r.location for r in run(ad.list_chunks("m1"))] == [ref.location]

    def test_sealed_chunks_are_not_listed_by_manifest(self, tmp_path):
        ad = FilesystemAdapter(tmp_path)
        run(ad.write_chunk(os.urandom(50).hex()))
        assert run(ad.list_chunks("anything")) == []
        assert run(ad.capacity())["chunk_count"] == 1

    def test_distinct_chunks_get_distinct_files(self, tmp_path):
        ad = FilesystemAdapter(tmp_path)
        a, b = (run(ad.write_chunk(os.urandom(40).hex())) for _ in range(2))
        assert a.location != b.location

    def test_garbage_that_is_not_text_safe_still_fails_loudly_elsewhere(self, tmp_path):
        ad = FilesystemAdapter(tmp_path)
        ref = run(ad.write_chunk("plain opaque text"))
        assert run(ad.read_chunk(ref)) == "plain opaque text"


class TestMasterKeyRecord:
    def test_starts_empty_and_never_overwrites(self):
        idx = Index(":memory:")
        assert idx.get_master_key_record() is None
        first = idx.init_master_key_record(b"s" * 16, "passphrase", b"c" * 32)
        again = idx.init_master_key_record(b"t" * 16, "keyfile", b"d" * 32)
        assert first == again == (b"s" * 16, "passphrase", b"c" * 32)

    def test_survives_reopen_plain_and_encrypted(self, tmp_path):
        for kw, name in (({}, "plain.db"), ({"passphrase": "ipp"}, "enc.db")):
            idx = Index(tmp_path / name, **kw)
            idx.init_master_key_record(b"s" * 16, "passphrase", b"c" * 32)
            idx.close()
            assert Index(tmp_path / name, **kw).get_master_key_record()[0] == b"s" * 16


class TestOpenKeyRing:
    def test_same_keys_in_a_new_process(self, tmp_path):
        db = tmp_path / "i.db"
        first = open_key_ring(Index(db), passphrase=PP)
        first_key = first.get_sub_key("a", 1).key
        second = open_key_ring(Index(db), passphrase=PP)  # a fresh Index object, as in a new process
        assert second.get_sub_key("a", 1).key == first_key
        assert second.master.salt == first.master.salt

    def test_different_stores_get_different_keys(self, tmp_path):
        a = open_key_ring(Index(tmp_path / "a.db"), passphrase=PP)
        b = open_key_ring(Index(tmp_path / "b.db"), passphrase=PP)
        assert a.master.salt != b.master.salt
        assert a.get_sub_key("x").key != b.get_sub_key("x").key

    def test_wrong_passphrase_is_a_clear_error(self, tmp_path):
        db = tmp_path / "i.db"
        open_key_ring(Index(db), passphrase=PP)
        with pytest.raises(ValueError, match="wrong passphrase"):
            open_key_ring(Index(db), passphrase="not it")

    def test_keyfile_stores(self, tmp_path):
        kf = tmp_path / "k.key"
        kf.write_bytes(b"key-material-key-material-key-1234")
        db = tmp_path / "i.db"
        a = open_key_ring(Index(db), keyfile=kf)
        b = open_key_ring(Index(db), keyfile=kf)
        assert a.get_sub_key("x").key == b.get_sub_key("x").key
        other = tmp_path / "other.key"
        other.write_bytes(b"different-material-different-0000")
        with pytest.raises(ValueError, match="wrong keyfile"):
            open_key_ring(Index(db), keyfile=other)

    def test_passphrase_and_keyfile_are_not_interchangeable(self, tmp_path):
        kf = tmp_path / "k.key"
        kf.write_bytes(b"key-material-key-material-key-1234")
        db = tmp_path / "i.db"
        open_key_ring(Index(db), passphrase=PP)
        with pytest.raises(ValueError, match="passphrase"):
            open_key_ring(Index(db), keyfile=kf)

    def test_an_encrypted_index_keeps_it_too(self, tmp_path):
        db = tmp_path / "i.db"
        a = open_key_ring(Index(db, passphrase="ipp"), passphrase=PP)
        b = open_key_ring(Index(db, passphrase="ipp"), passphrase=PP)
        assert a.master.salt == b.master.salt

    def test_the_check_value_does_not_reveal_the_key(self, tmp_path):
        idx = Index(tmp_path / "i.db")
        ring = open_key_ring(idx, passphrase=PP)
        salt, source, check = idx.get_master_key_record()
        assert check != ring.master.key and ring.master.key not in check


@pytest.mark.asyncio
class TestAcrossProcesses:
    async def test_sealed_data_is_readable_by_a_second_ring(self, tmp_path):
        """The original failure: put with one KeyRing, get with another."""
        from picard.adapters.memory import MemoryAdapter
        ad = MemoryAdapter(name="m", max_chunk_bytes=4096)
        idx_path = tmp_path / "i.db"
        o1 = Orchestrator([ad], Index(idx_path), block_size=1024,
                          key_ring=open_key_ring(Index(idx_path), passphrase=PP))
        data = os.urandom(3000)
        await o1.put("/f", data, PP)
        o2 = Orchestrator([ad], Index(idx_path), block_size=1024,
                          key_ring=open_key_ring(Index(idx_path), passphrase=PP))
        assert await o2.get("/f", PP) == data

    async def test_with_the_default_filesystem_store(self, tmp_path):
        idx_path, store = tmp_path / "i.db", tmp_path / "chunks"
        data = os.urandom(5000)
        o1 = Orchestrator([FilesystemAdapter(store)], Index(idx_path), block_size=1024,
                          key_ring=open_key_ring(Index(idx_path), passphrase=PP))
        await o1.put("/f", data, PP)
        o2 = Orchestrator([FilesystemAdapter(store)], Index(idx_path), block_size=1024,
                          key_ring=open_key_ring(Index(idx_path), passphrase=PP))
        assert await o2.get("/f", PP) == data
        assert (await o2.verify("/f"))["ok"]
        assert any("_sealed" in str(p) for p in store.rglob("*.pchk"))

    async def test_rotation_and_reseal_survive_a_restart(self, tmp_path):
        idx_path, store = tmp_path / "i.db", tmp_path / "chunks"
        mk = lambda: Orchestrator(  # noqa: E731 - a "new process" each call
            [FilesystemAdapter(store)], Index(idx_path), block_size=1024,
            key_ring=open_key_ring(Index(idx_path), passphrase=PP))
        data = os.urandom(3000)
        await mk().put("/f", data, PP)
        o = mk()
        o.rotate_key("filesystem")
        report = await mk().reseal()
        assert report["failed"] == 0 and report["resealed"] > 0
        assert await mk().get("/f", PP) == data
        assert (await mk().reseal())["resealed"] == 0


class TestCommandLine:
    def test_put_then_get_in_separate_invocations_with_the_default_store(self, tmp_path, monkeypatch):
        """picard put with a passphrase used to fail on the default store, and get could never read it."""
        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.setattr(cli, "_get_passphrase", lambda *a, **k: PP)
        src = tmp_path / "in.bin"
        src.write_bytes(os.urandom(70000))
        flags = ["--store", str(tmp_path / "chunks"), "--db", str(tmp_path / "idx.db")]
        r = CliRunner().invoke(cli.app, ["put", str(src), "--as", "/in.bin", *flags])
        assert r.exit_code == 0, r.output
        out = tmp_path / "out.bin"
        r = CliRunner().invoke(cli.app, ["get", "/in.bin", "-o", str(out), *flags])
        assert r.exit_code == 0, r.output
        assert out.read_bytes() == src.read_bytes()

    def test_wrong_passphrase_gives_a_clean_error(self, tmp_path, monkeypatch):
        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        src = tmp_path / "in.bin"
        src.write_bytes(b"secret" * 100)
        flags = ["--store", str(tmp_path / "chunks"), "--db", str(tmp_path / "idx.db")]
        monkeypatch.setattr(cli, "_get_passphrase", lambda *a, **k: PP)
        assert CliRunner().invoke(cli.app, ["put", str(src), "--as", "/s", *flags]).exit_code == 0
        monkeypatch.setattr(cli, "_get_passphrase", lambda *a, **k: "wrong")
        r = CliRunner().invoke(cli.app, ["get", "/s", "-o", str(tmp_path / "x"), *flags])
        assert r.exit_code != 0
        assert "wrong passphrase" in r.output
        assert "InvalidTag" not in r.output and "Traceback" not in r.output
