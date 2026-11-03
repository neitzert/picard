"""The MCP server offers what the CLI and the dashboard do.

It had 11 tools (put, get, ls, rm, mkdir, stat, tree, verify and three adapter helpers) against
about 40 CLI commands. Agents can now also copy, move, find, version, roll back, delete without
losing history, restore, purge, prune, rotate and re-seal keys, recover, and ask where the
passphrase comes from. PICARD_MCP_READONLY=1 turns the mutating ones off.
"""
from __future__ import annotations

import asyncio
import json
import os

import pytest

import picard.mcp_server as mod
from picard import cli

PP = "agent-passphrase"

NEW_TOOLS = {
    "picard_cp", "picard_mv", "picard_find", "picard_du", "picard_versions", "picard_rollback",
    "picard_trash", "picard_undelete", "picard_purge", "picard_prune", "picard_rotate_key",
    "picard_reseal", "picard_recover", "picard_keyring_status",
}


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    for var in ("PICARD_MCP_READONLY", "PICARD_RM_MODE", "PICARD_BLOCK_KDF", "PICARD_INDEX_PASSPHRASE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PICARD_PASSPHRASE", PP)
    monkeypatch.setenv("PICARD_STORE", str(tmp_path / "chunks"))
    monkeypatch.setenv("PICARD_DB", str(tmp_path / "index.db"))
    monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
    monkeypatch.setattr("picard.runtime.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
    mod._orch = None
    mod._index = None
    yield
    if mod._index is not None:
        mod._index.close()
    mod._orch = None
    mod._index = None


async def call(name, args=None):
    res = await mod.call_tool(name, args or {})
    text = res[0].text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


class TestToolList:
    @pytest.mark.asyncio
    async def test_all_tools_are_listed_and_well_formed(self):
        tools = await mod.list_tools()
        names = [t.name for t in tools]
        assert len(names) == len(set(names)) == 25
        assert NEW_TOOLS <= set(names)
        for t in tools:
            assert t.description and t.inputSchema["type"] == "object"
            props = t.inputSchema.get("properties", {})
            for req in t.inputSchema.get("required", []):
                assert req in props, f"{t.name}: required {req!r} is not a property"

    @pytest.mark.asyncio
    async def test_destructive_tools_say_so(self):
        by = {t.name: t.description for t in await mod.list_tools()}
        assert "PERMANENTLY" in by["picard_purge"] and "PERMANENTLY" in by["picard_prune"]
        assert "tombstone" in by["picard_rm"] and "picard_undelete" in by["picard_rm"]

    @pytest.mark.asyncio
    async def test_every_listed_tool_is_dispatched(self):
        """A tool in the list that call_tool does not know would be a dead end for an agent."""
        for t in await mod.list_tools():
            out = await call(t.name, {})
            assert "unknown tool" not in str(out), t.name


@pytest.mark.asyncio
class TestCopyMoveFind:
    async def test_cp_mv_find_du(self):
        await call("picard_put", {"path": "/docs/a.txt", "content": "alpha" * 300})
        assert (await call("picard_cp", {"src": "/docs/a.txt", "dst": "/docs/b.txt"}))["status"] == "copied"
        assert (await call("picard_mv", {"src": "/docs/b.txt", "dst": "/docs/c.txt"}))["status"] == "moved"
        assert await call("picard_get", {"path": "/docs/c.txt"}) == "alpha" * 300
        assert await call("picard_find", {"prefix": "/docs/"}) == ["/docs/a.txt", "/docs/c.txt"]
        du = await call("picard_du")
        assert du["total_files"] >= 2 and "history" in du and du["pending_deletes"] == 0

    async def test_paths_are_validated_and_sanitised(self):
        assert "src" in await call("picard_cp", {"src": "", "dst": "/x"})
        await call("picard_put", {"path": "/a.txt", "content": "x"})
        await call("picard_cp", {"src": "/zzz/../a.txt", "dst": "/b.txt"})
        assert await call("picard_get", {"path": "/b.txt"}) == "x"

    async def test_missing_source_is_an_error_not_a_crash(self):
        r = await call("picard_mv", {"src": "/nope", "dst": "/x"})
        assert str(r).startswith("error") and "FileNotFoundError" in r


@pytest.mark.asyncio
class TestHistoryAndDeletion:
    async def test_versions_get_and_rollback(self):
        await call("picard_put", {"path": "/v.txt", "content": "one"})
        await call("picard_put", {"path": "/v.txt", "content": "two"})
        versions = await call("picard_versions", {"path": "/v.txt"})
        assert [v["version"] for v in versions] == [1, 2]
        assert await call("picard_get", {"path": "/v.txt", "version": 1}) == "one"
        assert await call("picard_get", {"path": "/v.txt"}) == "two"
        r = await call("picard_rollback", {"path": "/v.txt", "version": 1})
        assert r["status"] == "rolled_back" and r["version"] == 3
        assert await call("picard_get", {"path": "/v.txt"}) == "one"

    async def test_rm_purge_is_permanent_by_default(self):
        await call("picard_put", {"path": "/p.txt", "content": "bye"})
        r = await call("picard_rm", {"path": "/p.txt"})
        assert r == {"status": "deleted", "path": "/p.txt", "mode": "purge", "restorable": False}
        assert await call("picard_trash") == []
        assert (await call("picard_rm", {"path": "/p.txt"}))["status"] == "not_found"

    async def test_tombstone_trash_undelete(self):
        await call("picard_put", {"path": "/t.txt", "content": "keep me"})
        r = await call("picard_rm", {"path": "/t.txt", "mode": "tombstone"})
        assert r["restorable"] is True and r["mode"] == "tombstone"
        assert "error" in str(await call("picard_get", {"path": "/t.txt"})).lower()
        (row,) = await call("picard_trash")
        assert row["path"] == "/t.txt" and row["last_version"] == 1
        assert await call("picard_get", {"path": "/t.txt", "version": 1}) == "keep me"
        assert (await call("picard_undelete", {"path": "/t.txt"}))["status"] == "restored"
        assert await call("picard_get", {"path": "/t.txt"}) == "keep me"
        assert "FileExistsError" in await call("picard_undelete", {"path": "/t.txt"})

    async def test_purge_and_prune(self):
        for i in range(4):
            await call("picard_put", {"path": "/h.txt", "content": f"v{i}" * 400})
        r = await call("picard_prune", {"path": "/h.txt", "keep": 2})
        assert r["removed_versions"] == 2 and r["freed_chunks"] >= 2 and r["pending_chunks"] == 0
        assert [v["version"] for v in await call("picard_versions", {"path": "/h.txt"})] == [3, 4]
        await call("picard_rm", {"path": "/h.txt", "mode": "tombstone"})
        assert (await call("picard_purge", {"path": "/h.txt"}))["status"] == "purged"
        assert await call("picard_trash") == []
        assert (await call("picard_purge", {"path": "/h.txt"}))["status"] == "not_found"

    async def test_argument_checks(self):
        await call("picard_put", {"path": "/a", "content": "x"})
        assert "mode must be" in await call("picard_rm", {"path": "/a", "mode": "shred"})
        assert "at least 1" in await call("picard_prune", {"path": "/a", "keep": 0})


@pytest.mark.asyncio
class TestKeysAndMaintenance:
    async def _sealed(self, tmp_path):
        """A store the CLI sealed, then the MCP server opens with the same passphrase."""
        orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "index.db", passphrase=PP)
        await orch.put("/sealed.txt", b"sealed by the cli " * 100, PP)
        orch._index.close()

    async def test_rotate_then_reseal(self, tmp_path):
        await self._sealed(tmp_path)
        before = await call("picard_get", {"path": "/sealed.txt"})
        r = await call("picard_rotate_key", {"adapter": "filesystem"})
        assert r["status"] == "rotated" and r["new_chunks_use_key_version"] == 2
        dry = await call("picard_reseal", {"dry_run": True})
        assert dry["resealed"] > 0
        report = await call("picard_reseal", {})
        assert report["failed"] == 0 and report["resealed"] == dry["resealed"]
        again = await call("picard_reseal", {})
        assert again["resealed"] == 0 and again["already_current"] > 0
        assert await call("picard_get", {"path": "/sealed.txt"}) == before

    async def test_reseal_filters(self, tmp_path):
        await self._sealed(tmp_path)
        await call("picard_rotate_key", {"adapter": "filesystem"})
        assert (await call("picard_reseal", {"path": "/elsewhere", "dry_run": True}))["scanned"] == 0
        assert "LookupError" in await call("picard_reseal", {"adapter": "nope"})

    async def test_rotate_unknown_adapter_and_unsealed_store(self):
        await call("picard_put", {"path": "/x", "content": "y"})
        assert "ValueError" in await call("picard_reseal", {}), "an unsealed store has nothing to re-seal"
        assert "error" in str(await call("picard_rotate_key", {"adapter": "filesystem"}))

    async def test_recover(self):
        r = await call("picard_recover", {})
        assert set(r) >= {"recovered", "cleaned_chunks", "failed_chunks", "skipped_in_flight"}
        assert (await call("picard_recover", {"force": True}))["recovered"] == 0

    async def test_keyring_status_never_leaks_the_passphrase(self, tmp_path):
        await self._sealed(tmp_path)
        r = await call("picard_keyring_status")
        assert r["store_is_sealed"] is True and r["passphrase_source"].startswith("environment")
        assert r["index"].endswith("index.db")
        assert PP not in json.dumps(r)

    async def test_keyring_status_with_the_system_keyring(self, tmp_path, monkeypatch):
        from picard import passphrase as pw
        monkeypatch.delenv("PICARD_PASSPHRASE")
        await call("picard_ls", {"path": "/"})            # opens the store, so the index path is known
        pw.set_passphrase(PP, mod._index.path)
        r = await call("picard_keyring_status")
        assert r["passphrase_source"] == "system keyring (this store)" and r["keyring_available"] is True


@pytest.mark.asyncio
class TestReadOnlyMode:
    async def test_mutating_tools_are_hidden_and_refused(self, monkeypatch):
        await call("picard_put", {"path": "/keep.txt", "content": "intact"})
        monkeypatch.setenv("PICARD_MCP_READONLY", "1")
        listed = {t.name for t in await mod.list_tools()}
        assert listed.isdisjoint(mod.MUTATING_TOOLS)
        assert {"picard_get", "picard_ls", "picard_find", "picard_versions", "picard_trash",
                "picard_du", "picard_verify", "picard_keyring_status"} <= listed
        for name, args in {
            "picard_put": {"path": "/x", "content": "y"}, "picard_rm": {"path": "/keep.txt"},
            "picard_purge": {"path": "/keep.txt"}, "picard_prune": {"path": "/keep.txt", "keep": 1},
            "picard_mv": {"src": "/keep.txt", "dst": "/z"}, "picard_cp": {"src": "/keep.txt", "dst": "/z"},
            "picard_rotate_key": {"adapter": "filesystem"}, "picard_reseal": {},
            "picard_recover": {}, "picard_undelete": {"path": "/keep.txt"}, "picard_mkdir": {"path": "/d"},
            "picard_rollback": {"path": "/keep.txt", "version": 1},
        }.items():
            out = await call(name, args)
            assert "PICARD_MCP_READONLY" in str(out), name
        assert await call("picard_get", {"path": "/keep.txt"}) == "intact"
        assert await call("picard_find", {"prefix": "/"}) == ["/keep.txt"]

    async def test_every_mutating_tool_is_known(self):
        names = {t.name for t in await mod.list_tools()}
        assert mod.MUTATING_TOOLS <= names

    @pytest.mark.parametrize("value", ["1", "true", "YES", "on"])
    async def test_accepted_spellings(self, monkeypatch, value):
        monkeypatch.setenv("PICARD_MCP_READONLY", value)
        assert mod._readonly() is True

    @pytest.mark.parametrize("value", ["", "0", "no", "false"])
    async def test_off_by_default_and_when_falsey(self, monkeypatch, value):
        monkeypatch.setenv("PICARD_MCP_READONLY", value)
        assert mod._readonly() is False
