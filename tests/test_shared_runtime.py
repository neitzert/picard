"""Every entry point opens a store the same way, and unattended ones find the passphrase in the system keyring.

Before: the dashboard, MCP server and WebDAV each wired their own index and adapters (MCP even read
adapters from the wrong file), read the passphrase from an environment variable only, and none could
open a sealed store at all. These tests pin the shared behaviour.
"""
from __future__ import annotations

import asyncio
import os

import pytest
from typer.testing import CliRunner

from picard import cli, passphrase as pw
from picard.adapters.filesystem import FilesystemAdapter
from picard.config import default_index_path, default_store_dir
from picard.index import Index
from picard.keys import SealedStoreError, open_key_ring, ring_for_store
from picard.orchestrator import Orchestrator
from picard.runtime import build_adapters, build_runtime

PP = "correct horse"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for var in ("PICARD_PASSPHRASE", "PICARD_DB", "PICARD_STORE", "PICARD_INDEX_PASSPHRASE",
                "PICARD_RM_MODE", "PICARD_BLOCK_KDF"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
    monkeypatch.setattr("picard.runtime.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
    monkeypatch.setattr("picard.web.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")


@pytest.fixture
def no_prompt(monkeypatch):
    """Fail loudly if anything asks a human for a passphrase."""
    def boom(*a, **k):
        raise AssertionError("asked for a passphrase interactively")
    monkeypatch.setattr("getpass.getpass", boom)


def run_sync(coro):
    """Run a coroutine to completion from sync or async test code alike (own thread, own loop)."""
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, coro).result()


def put_sealed(db, store, data=b"sealed contents " * 100, path="/f"):
    """What `picard put` does: a store whose chunks are sealed under the passphrase."""
    orch = cli._make_orchestrator(store, db, passphrase=PP)
    run_sync(orch.put(path, data, PP))
    orch._index.close()
    return data


class TestPassphraseLookup:
    def test_store_ids_are_stable_and_distinct(self, tmp_path):
        a, b = tmp_path / "a.db", tmp_path / "b.db"
        assert pw.store_id(a) == pw.store_id(a) and pw.store_id(a) != pw.store_id(b)
        assert pw.store_id(a).startswith("store-")

    def test_roundtrip_through_the_keyring(self, tmp_path):
        db = tmp_path / "i.db"
        assert pw.get_passphrase(db) is None
        pw.set_passphrase(PP, db)
        assert pw.get_passphrase(db) == PP
        assert pw.passphrase_source(db) == "system keyring (this store)"

    def test_environment_wins(self, tmp_path, monkeypatch):
        db = tmp_path / "i.db"
        pw.set_passphrase("from keyring", db)
        monkeypatch.setenv("PICARD_PASSPHRASE", "from env")
        assert pw.get_passphrase(db) == "from env"
        assert pw.passphrase_source(db).startswith("environment")

    def test_this_store_beats_the_default_and_stores_are_separate(self, tmp_path):
        a, b = tmp_path / "a.db", tmp_path / "b.db"
        pw.set_passphrase("for everyone", default=True)
        pw.set_passphrase("only a", a)
        assert pw.get_passphrase(a) == "only a"
        assert pw.get_passphrase(b) == "for everyone"
        assert pw.passphrase_source(b) == "system keyring (default entry)"

    def test_clear(self, tmp_path):
        db = tmp_path / "i.db"
        pw.set_passphrase(PP, db)
        assert pw.clear_passphrase(db) is True
        assert pw.get_passphrase(db) is None
        assert pw.clear_passphrase(db) is False

    def test_source_never_reveals_the_secret(self, tmp_path):
        db = tmp_path / "i.db"
        pw.set_passphrase(PP, db)
        assert PP not in str(pw.passphrase_source(db))

    def test_empty_passphrase_is_refused(self, tmp_path):
        with pytest.raises(ValueError):
            pw.set_passphrase("", tmp_path / "i.db")

    def test_no_keyring_means_none_not_an_error(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pw, "_backend", lambda: None)
        assert pw.get_passphrase(tmp_path / "i.db") is None
        assert pw.passphrase_source(tmp_path / "i.db") is None
        assert pw.keyring_available() is False
        with pytest.raises(pw.KeyringUnavailable):
            pw.set_passphrase(PP, tmp_path / "i.db")
        with pytest.raises(pw.KeyringUnavailable):
            pw.clear_passphrase(tmp_path / "i.db")

    def test_a_stub_backend_counts_as_unavailable(self, monkeypatch):
        import keyring
        import keyring.backends.fail
        monkeypatch.setattr(keyring, "get_keyring", lambda: keyring.backends.fail.Keyring())
        assert pw.keyring_available() is False


class TestRingForStore:
    def test_a_store_that_was_never_sealed_stays_unsealed(self, tmp_path):
        idx = Index(tmp_path / "i.db")
        ring, got = ring_for_store(idx, idx.path)
        assert ring is None and got is None
        pw.set_passphrase(PP, idx.path)
        assert ring_for_store(idx, idx.path) == (None, PP)

    def test_a_sealed_store_opens_with_the_keyring_passphrase(self, tmp_path):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        put_sealed(db, store)
        pw.set_passphrase(PP, db)
        idx = Index(db)
        ring, got = ring_for_store(idx, db)
        assert got == PP
        assert ring.master.salt == open_key_ring(Index(db), passphrase=PP).master.salt

    def test_a_sealed_store_without_a_passphrase_says_what_to_do(self, tmp_path):
        db = tmp_path / "i.db"
        put_sealed(db, tmp_path / "chunks")
        with pytest.raises(SealedStoreError, match="picard keyring set"):
            ring_for_store(Index(db), db)

    def test_a_wrong_stored_passphrase_is_a_clear_error(self, tmp_path):
        db = tmp_path / "i.db"
        put_sealed(db, tmp_path / "chunks")
        pw.set_passphrase("not it", db)
        with pytest.raises(ValueError, match="wrong passphrase"):
            ring_for_store(Index(db), db)


class TestSharedPaths:
    def test_index_path_precedence(self, tmp_path, monkeypatch):
        (tmp_path / "config.toml").write_text(f'[general]\nindex_db = "{(tmp_path / "from_config.db").as_posix()}"\n')
        assert default_index_path() == tmp_path / "from_config.db"
        monkeypatch.setenv("PICARD_DB", str(tmp_path / "from_env.db"))
        assert default_index_path() == tmp_path / "from_env.db"

    def test_store_dir(self, tmp_path, monkeypatch):
        assert default_store_dir().name == "chunks"
        monkeypatch.setenv("PICARD_STORE", str(tmp_path / "s"))
        assert default_store_dir() == tmp_path / "s"

    def test_the_cli_follows_the_config_index_too(self, tmp_path, monkeypatch):
        """The CLI and MCP used to ignore index_db and always took ~/.picard/index.db."""
        (tmp_path / "config.toml").write_text(f'[general]\nindex_db = "{(tmp_path / "x.db").as_posix()}"\n')
        assert default_index_path() == tmp_path / "x.db"


class TestBuildAdapters:
    def _cfg(self, tmp_path, body):
        from picard.config import load_config
        p = tmp_path / "config.toml"
        p.write_text(body, encoding="utf-8")
        return load_config(p)

    def test_falls_back_to_the_filesystem_store(self, tmp_path):
        (ad,) = build_adapters(self._cfg(tmp_path, ""), tmp_path / "chunks")
        assert isinstance(ad, FilesystemAdapter)

    def test_a_failing_adapter_is_reported_not_swallowed(self, tmp_path):
        cfg = self._cfg(tmp_path, '[[adapters]]\nname = "bad"\ntype = "no-such-type"\n')
        warnings = []
        adapters = build_adapters(cfg, tmp_path / "chunks", warn=warnings.append)
        assert warnings and "bad" in warnings[0] and "no-such-type" in warnings[0]
        assert isinstance(adapters[0], FilesystemAdapter)  # still usable

    def test_raid_pools_keep_their_erasure_parameters(self, tmp_path):
        """The dashboard used to drop erasure_k / erasure_m and use the defaults."""
        body = "".join(
            f'[[adapters]]\nname = "m{i}"\ntype = "memory"\n\n' for i in range(5)
        ) + ('[[raid]]\nname = "p"\nlevel = "erasure"\nadapters = ["m0","m1","m2","m3","m4"]\n'
             'erasure_k = 3\nerasure_m = 5\n')
        pytest.importorskip("zfec")
        (pool,) = build_adapters(self._cfg(tmp_path, body), tmp_path / "chunks")
        assert (pool._erasure_k, pool._erasure_m) == (3, 5)

    def test_pooled_members_are_not_listed_twice(self, tmp_path):
        body = ('[[adapters]]\nname = "a"\ntype = "memory"\n\n[[adapters]]\nname = "b"\ntype = "memory"\n\n'
                '[[adapters]]\nname = "c"\ntype = "memory"\n\n'
                '[[raid]]\nname = "p"\nlevel = "raid1"\nadapters = ["a","b"]\n')
        adapters = build_adapters(self._cfg(tmp_path, body), tmp_path / "chunks")
        assert len(adapters) == 2 and adapters[0].profile().name.startswith("raid-pool")


@pytest.mark.asyncio
class TestBuildRuntime:
    async def test_a_sealed_store_is_opened_from_the_keyring_with_no_prompt_and_no_env(self, tmp_path, no_prompt):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        data = put_sealed(db, store)
        pw.set_passphrase(PP, db)
        rt = build_runtime(db_path=db, store_dir=store)
        try:
            assert rt.key_ring is not None and rt.passphrase == PP
            assert await rt.orchestrator.get("/f", rt.passphrase) == data
            assert (await rt.orchestrator.verify("/f"))["ok"]
        finally:
            rt.close()

    async def test_a_sealed_store_without_a_passphrase_is_refused_and_leaves_nothing_open(self, tmp_path):
        db = tmp_path / "i.db"
        put_sealed(db, tmp_path / "chunks")
        with pytest.raises(SealedStoreError):
            build_runtime(db_path=db, store_dir=tmp_path / "chunks")
        Index(db).close()  # not locked or left half open

    async def test_an_unsealed_store_needs_no_passphrase_to_open(self, tmp_path):
        rt = build_runtime(db_path=tmp_path / "i.db", store_dir=tmp_path / "chunks")
        try:
            assert rt.key_ring is None and rt.passphrase is None
        finally:
            rt.close()

    async def test_environment_passphrase_still_works(self, tmp_path, monkeypatch):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        data = put_sealed(db, store)
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        rt = build_runtime(db_path=db, store_dir=store)
        try:
            assert await rt.orchestrator.get("/f", rt.passphrase) == data
        finally:
            rt.close()

    async def test_honours_the_config(self, tmp_path):
        (tmp_path / "config.toml").write_text(
            '[general]\nblock_size = 4096\nrm_mode = "tombstone"\nblock_kdf = "per-block"\n')
        rt = build_runtime(db_path=tmp_path / "i.db", store_dir=tmp_path / "chunks")
        try:
            o = rt.orchestrator
            assert (o._block_size, o._rm_mode, o._per_file_kdf) == (4096, "tombstone", False)
        finally:
            rt.close()

    async def test_a_broken_config_warns_and_uses_defaults(self, tmp_path):
        (tmp_path / "config.toml").write_text("[general]\nblock_size = 5\n")
        warnings = []
        rt = build_runtime(db_path=tmp_path / "i.db", store_dir=tmp_path / "chunks", warn=warnings.append)
        try:
            assert warnings and "config" in warnings[0]
        finally:
            rt.close()


@pytest.mark.asyncio
class TestMixedSealedAndPlainChunks:
    """The CLI seals, an unsealed first write from the dashboard does not; both live in one store."""

    async def test_plain_then_sealed_in_one_store(self, tmp_path):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        plain = Orchestrator([FilesystemAdapter(store)], Index(db), block_size=1024)
        await plain.put("/plain", b"written before the store was sealed" * 50, PP)
        plain._index.close()
        put_sealed(db, store, path="/sealed")
        ring_orch = cli._make_orchestrator(store, db, passphrase=PP)
        assert await ring_orch.get("/plain", PP) == b"written before the store was sealed" * 50
        assert await ring_orch.get("/sealed", PP) == b"sealed contents " * 100
        assert (await ring_orch.verify("/plain"))["ok"] and (await ring_orch.verify("/sealed"))["ok"]

    async def test_reading_a_sealed_chunk_without_a_key_says_so(self, tmp_path):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        put_sealed(db, store)
        keyless = Orchestrator([FilesystemAdapter(store)], Index(db), block_size=1024)
        with pytest.raises(SealedStoreError, match="sealed"):
            await keyless.get("/f", PP)

    async def test_reseal_leaves_plain_chunks_alone_and_counts_them(self, tmp_path):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        plain = Orchestrator([FilesystemAdapter(store)], Index(db), block_size=1024)
        await plain.put("/plain", b"x" * 3000, PP)
        plain._index.close()
        put_sealed(db, store, path="/sealed")
        orch = cli._make_orchestrator(store, db, passphrase=PP)
        orch.rotate_key("filesystem")
        report = await orch.reseal()
        assert report["unsealed"] > 0 and report["resealed"] > 0 and report["failed"] == 0
        assert await orch.get("/plain", PP) == b"x" * 3000
        assert await orch.get("/sealed", PP) == b"sealed contents " * 100


@pytest.mark.asyncio
class TestMcpServer:
    @pytest.fixture(autouse=True)
    def isolate(self, tmp_path, monkeypatch):
        import picard.mcp_server as mod
        monkeypatch.setenv("PICARD_STORE", str(tmp_path / "chunks"))
        monkeypatch.setenv("PICARD_DB", str(tmp_path / "i.db"))
        mod._orch = None
        mod._index = None
        yield mod
        mod._orch = None
        mod._index = None

    async def _call(self, mod, name, args=None):
        res = await mod.call_tool(name, args or {})
        return res[0].text

    async def test_reads_a_sealed_store_using_only_the_keyring(self, isolate, tmp_path, no_prompt):
        put_sealed(tmp_path / "i.db", tmp_path / "chunks")
        pw.set_passphrase(PP, tmp_path / "i.db")
        assert (await self._call(isolate, "picard_get", {"path": "/f"})) == "sealed contents " * 100

    async def test_writes_into_a_sealed_store_stay_readable_by_the_cli(self, isolate, tmp_path, no_prompt):
        put_sealed(tmp_path / "i.db", tmp_path / "chunks")
        pw.set_passphrase(PP, tmp_path / "i.db")
        await self._call(isolate, "picard_put", {"path": "/from-mcp", "content": "hello from an agent"})
        isolate._index.close()
        orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "i.db", passphrase=PP)
        assert run_sync(orch.get("/from-mcp", PP)) == b"hello from an agent"

    async def test_a_sealed_store_without_a_passphrase_explains_how_to_fix_it(self, isolate, tmp_path):
        put_sealed(tmp_path / "i.db", tmp_path / "chunks")
        out = await self._call(isolate, "picard_get", {"path": "/f"})
        assert out.startswith("error") and "picard keyring set" in out

    async def test_uses_the_adapters_from_config_toml(self, isolate, tmp_path, monkeypatch):
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        """It read picard.toml (the Tor/LLM/credentials file), so the dashboard's adapters never loaded."""
        extra = tmp_path / "extra"
        (tmp_path / "config.toml").write_text(
            f'[[adapters]]\nname = "files"\ntype = "filesystem"\nroot_dir = "{extra.as_posix()}"\n')
        await self._call(isolate, "picard_put", {"path": "/f", "content": "x" * 3000})
        assert any(extra.rglob("*.pchk")), "chunks should land in the configured adapter"

    async def test_missing_passphrase_message_names_both_ways(self, isolate, monkeypatch):
        r = await self._call(isolate, "picard_put", {"path": "/x", "content": "y"})
        assert "PICARD_PASSPHRASE" in r and "picard keyring set" in r


class TestWebAndWebdav:
    def test_dashboard_refuses_to_start_on_a_sealed_store_without_a_passphrase(self, tmp_path, monkeypatch, capsys):
        from picard import web
        db = tmp_path / "i.db"
        put_sealed(db, tmp_path / "chunks")
        monkeypatch.setenv("PICARD_DB", str(db))
        monkeypatch.setenv("PICARD_STORE", str(tmp_path / "chunks"))
        with pytest.raises(SystemExit) as exc:
            web.serve()
        assert exc.value.code == 1
        assert "picard keyring set" in capsys.readouterr().err

    def test_dashboard_finds_the_upload_passphrase_in_the_keyring(self, tmp_path, monkeypatch):
        from picard import web
        idx = Index(tmp_path / "i.db")
        monkeypatch.setattr(web, "_index", idx)
        assert web._data_passphrase() is None
        pw.set_passphrase(PP, idx.path)
        assert web._data_passphrase() == PP
        monkeypatch.setenv("PICARD_PASSPHRASE", "env wins")
        assert web._data_passphrase() == "env wins"

    def test_dashboard_upload_error_names_both_options(self, tmp_path, monkeypatch):
        import httpx

        from picard import web

        class FakeOrch:
            pass

        monkeypatch.setattr(web, "_orch", FakeOrch())
        monkeypatch.setattr(web, "_index", Index(tmp_path / "i.db"))

        async def go():
            transport = httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40010))
            async with httpx.AsyncClient(
                transport=transport, base_url="http://127.0.0.1:8471",
                headers={"X-Picard-Token": web._AUTH_TOKEN, "Origin": "http://127.0.0.1:8471"},
            ) as c:
                return await c.post("/api/fs/write", files={"file": ("a.txt", b"hi")}, data={"path": "/"})

        r = asyncio.run(go())
        assert r.status_code == 500 and "PICARD_PASSPHRASE" in r.text and "picard keyring set" in r.text

    def test_webdav_opens_the_store_through_the_shared_builder(self, tmp_path, monkeypatch):
        pytest.importorskip("wsgidav")
        from picard import webdav_server
        called = {}

        def fake_build(**kw):
            called.update(kw)
            raise SealedStoreError("sealed")

        monkeypatch.setattr("picard.runtime.build_runtime", fake_build)
        with pytest.raises(SealedStoreError):
            webdav_server.serve_webdav(port=0, passphrase="given", index_passphrase="ipp")
        assert called["passphrase"] == "given" and called["index_passphrase"] == "ipp"


class TestKeyringCommands:
    def run(self, *args):
        return CliRunner().invoke(cli.app, ["keyring", *args])

    def test_set_status_clear(self, tmp_path, monkeypatch):
        db = tmp_path / "i.db"
        answers = iter([PP, PP])
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: next(answers))
        r = self.run("set", "--db", str(db))
        assert r.exit_code == 0 and "stored for" in r.output
        assert pw.get_passphrase(db) == PP
        r = self.run("status", "--db", str(db))
        assert "system keyring (this store)" in r.output and PP not in r.output
        assert self.run("clear", "--db", str(db)).exit_code == 0
        assert pw.get_passphrase(db) is None
        assert self.run("clear", "--db", str(db)).exit_code == 1

    def test_mismatch_stores_nothing(self, tmp_path, monkeypatch):
        answers = iter(["one", "two"])
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: next(answers))
        r = self.run("set", "--db", str(tmp_path / "i.db"))
        assert r.exit_code == 1 and pw.get_passphrase(tmp_path / "i.db") is None

    def test_default_entry(self, tmp_path, monkeypatch):
        answers = iter([PP, PP])
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: next(answers))
        assert self.run("set", "--default", "--db", str(tmp_path / "i.db")).exit_code == 0
        assert pw.get_passphrase(tmp_path / "other.db") == PP

    def test_status_reports_a_sealed_store(self, tmp_path):
        db = tmp_path / "i.db"
        put_sealed(db, tmp_path / "chunks")
        r = self.run("status", "--db", str(db))
        assert "sealed:     yes" in r.output and "none found" in r.output

    def test_unavailable_keyring_is_an_error_not_a_crash(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pw, "_backend", lambda: None)
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: PP)
        assert self.run("set", "--db", str(tmp_path / "i.db")).exit_code == 1
        assert self.run("clear", "--db", str(tmp_path / "i.db")).exit_code == 1


class TestCliUsesTheKeyring:
    def test_put_and_get_never_prompt_when_the_keyring_has_the_passphrase(self, tmp_path, no_prompt):
        db, store = tmp_path / "i.db", tmp_path / "chunks"
        pw.set_passphrase(PP, db)
        src = tmp_path / "in.bin"
        src.write_bytes(os.urandom(5000))
        flags = ["--store", str(store), "--db", str(db)]
        assert CliRunner().invoke(cli.app, ["put", str(src), "--as", "/in", *flags]).exit_code == 0
        out = tmp_path / "out.bin"
        assert CliRunner().invoke(cli.app, ["get", "/in", "-o", str(out), *flags]).exit_code == 0
        assert out.read_bytes() == src.read_bytes()

    def test_environment_beats_the_prompt(self, tmp_path, monkeypatch, no_prompt):
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        assert cli._get_passphrase(tmp_path / "i.db") == PP

    def test_it_prompts_only_as_a_last_resort(self, tmp_path, monkeypatch):
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: "typed")
        assert cli._get_passphrase(tmp_path / "i.db") == "typed"

    def test_an_empty_prompt_is_refused(self, tmp_path, monkeypatch):
        import typer
        monkeypatch.setattr("getpass.getpass", lambda *a, **k: "")
        with pytest.raises(typer.Exit):
            cli._get_passphrase(tmp_path / "i.db")
