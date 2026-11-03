"""Soft delete: rm can leave a deletion marker and keep history.

rm_mode = "purge" (default) frees everything. rm_mode = "tombstone" makes a
deletion marker the newest version: the file disappears from listings and reads,
its versions and chunks stay, undelete() restores it, purge() and prune() give the
space back.
"""
from __future__ import annotations

import asyncio
import os

import httpx
import pytest
from typer.testing import CliRunner

from picard import web
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.config import (
    DEFAULT_RM_MODE,
    PicardConfig,
    load_config,
    orchestrator_options,
    rm_mode_setting,
)
from picard.index import Index
from picard.manifest import Manifest
from picard.orchestrator import Orchestrator

PP = "pw"


class MemAdapter(Adapter):
    def __init__(self, name="mem"):
        self.name = name
        self.store: dict[str, str] = {}
        self._n = 0
        self.refuse_deletes = False

    def profile(self):
        return AdapterProfile(name=self.name, max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name=self.name, location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        if self.refuse_deletes:
            raise RuntimeError("backend refuses deletes")
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(rm_mode="tombstone", **kw):
    idx = Index(":memory:")
    ad = MemAdapter()
    return Orchestrator([ad], idx, block_size=1024, rm_mode=rm_mode, **kw), idx, ad


DATA = os.urandom(2500)


@pytest.mark.asyncio
class TestHiding:
    async def test_deleted_file_vanishes_everywhere(self):
        orch, idx, ad = make()
        await orch.put("/docs/a.txt", DATA, PP)
        await orch.mkdir("/docs", parents=True)
        assert await orch.rm("/docs/a.txt") is True
        assert "/docs/a.txt" not in await orch.ls()
        assert await orch.ls("/docs") == []
        assert await orch.find("/docs") == ["/docs"]
        with pytest.raises(FileNotFoundError):
            await orch.get("/docs/a.txt", PP)
        with pytest.raises(FileNotFoundError):
            await orch.info("/docs/a.txt")
        with pytest.raises(FileNotFoundError):
            await orch.verify("/docs/a.txt")
        with pytest.raises(FileNotFoundError):
            await orch.read_range("/docs/a.txt", 0, 10, PP)
        flat = [e["path"] for e in (await orch.tree("/"))["children"][0].get("children", [])]
        assert "/docs/a.txt" not in flat
        assert idx.list_file_summaries() == [] or all(
            s["path"] != "/docs/a.txt" for s in idx.list_file_summaries())
        assert (await orch.du())["total_files"] == 1  # only the directory

    async def test_chunks_and_history_stay(self):
        orch, idx, ad = make()
        await orch.put("/f", DATA, PP)
        before = dict(ad.store)
        await orch.rm("/f")
        assert ad.store == before
        versions = await orch.list_versions("/f")
        assert [v["file_type"] for v in versions] == ["regular", "tombstone"]
        assert await orch.get_version("/f", 1, PP) == DATA
        with pytest.raises(FileNotFoundError, match="deletion marker"):
            await orch.get_version("/f", 2, PP)

    async def test_deleting_twice_is_a_noop(self):
        orch, _, _ = make()
        await orch.put("/f", b"x", PP)
        assert await orch.rm("/f") is True
        assert await orch.rm("/f") is False
        assert [v["file_type"] for v in await orch.list_versions("/f")] == ["regular", "tombstone"]

    async def test_deleted_listing_reports_what_could_return(self):
        orch, _, _ = make()
        await orch.put("/f", DATA, PP)
        await orch.put("/f", b"second", PP)
        await orch.rm("/f")
        (row,) = await orch.deleted()
        assert row["path"] == "/f" and row["last_version"] == 2 and row["last_size"] == 6
        assert row["tombstone_version"] == 3 and row["deleted_at"]
        await orch.put("/other", b"x", PP)
        assert [r["path"] for r in await orch.deleted()] == ["/f"]

    async def test_rm_of_a_missing_path(self):
        orch, _, _ = make()
        assert await orch.rm("/nope") is False

    async def test_directories_and_symlinks_are_purged_not_tombstoned(self):
        orch, idx, _ = make()
        await orch.mkdir("/d")
        await orch.put("/f", b"x", PP)
        await orch.symlink("/link", "/f")
        assert await orch.rm("/d") and await orch.rm("/link")
        assert idx.get_manifests_by_path("/d") == [] and idx.get_manifests_by_path("/link") == []
        assert await orch.deleted() == []

    async def test_non_empty_directory_is_still_refused(self):
        orch, _, _ = make()
        await orch.mkdir("/d")
        await orch.put("/d/f", b"x", PP)
        with pytest.raises(OSError, match="not empty"):
            await orch.rm("/d")

    async def test_deleted_files_do_not_keep_a_directory_non_empty(self):
        orch, _, _ = make()
        await orch.mkdir("/d")
        await orch.put("/d/f", b"x", PP)
        await orch.rm("/d/f")
        assert await orch.rm("/d") is True


@pytest.mark.asyncio
class TestUndelete:
    async def test_restores_the_newest_version(self):
        orch, _, _ = make()
        await orch.put("/f", b"one", PP)
        await orch.put("/f", b"two", PP)
        await orch.rm("/f")
        m = await orch.undelete("/f")
        assert m.version == 2
        assert await orch.get("/f", PP) == b"two"
        assert await orch.ls() == ["/f"]
        assert [v["file_type"] for v in await orch.list_versions("/f")] == ["regular", "regular"]

    async def test_not_deleted_and_unknown(self):
        orch, _, _ = make()
        await orch.put("/f", b"x", PP)
        with pytest.raises(FileExistsError):
            await orch.undelete("/f")
        with pytest.raises(FileNotFoundError):
            await orch.undelete("/nope")

    async def test_cannot_undelete_over_a_new_file(self):
        orch, _, _ = make()
        await orch.put("/f", b"old", PP)
        await orch.rm("/f")
        await orch.put("/f", b"new", PP)
        with pytest.raises(FileExistsError):
            await orch.undelete("/f")
        assert await orch.get("/f", PP) == b"new"
        assert await orch.get_version("/f", 1, PP) == b"old"
        assert [v["version"] for v in await orch.list_versions("/f")] == [1, 2, 3]
        assert await orch.deleted() == []

    async def test_nothing_to_restore_after_history_was_pruned(self):
        orch, _, _ = make()
        await orch.put("/f", b"x", PP)
        await orch.rm("/f")
        await orch.prune("/f", keep=1)  # only the marker survives
        with pytest.raises(FileNotFoundError, match="history was purged"):
            await orch.undelete("/f")

    async def test_rollback_works_on_a_deleted_path(self):
        orch, _, _ = make()
        await orch.put("/f", b"keep me", PP)
        await orch.rm("/f")
        await orch.rollback("/f", 1)
        assert await orch.get("/f", PP) == b"keep me"
        with pytest.raises(FileNotFoundError, match="deletion marker"):
            await orch.rollback("/f", 2)


@pytest.mark.asyncio
class TestPurgeAndPrune:
    async def test_purge_frees_everything_even_behind_a_marker(self):
        orch, idx, ad = make()
        await orch.put("/f", DATA, PP)
        await orch.put("/f", os.urandom(2500), PP)
        await orch.rm("/f")
        assert ad.store
        assert await orch.purge("/f") is True
        assert ad.store == {}
        assert idx.get_manifests_by_path("/f") == []
        assert await orch.deleted() == []

    async def test_purge_a_live_file_and_a_missing_one(self):
        orch, _, ad = make()
        await orch.put("/f", DATA, PP)
        assert await orch.purge("/f") is True and ad.store == {}
        assert await orch.purge("/f") is False

    async def test_purge_leaves_shared_chunks_alone(self):
        orch, _, ad = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/a")        # marker only
        await orch.purge("/a")
        assert await orch.get("/b", PP) == DATA
        await orch.purge("/b")
        assert ad.store == {}

    async def test_marker_rm_keeps_the_copy_readable_too(self):
        orch, _, _ = make()
        await orch.put("/a", DATA, PP)
        await orch.cp("/a", "/b")
        await orch.rm("/a")
        assert await orch.get("/b", PP) == DATA
        assert await orch.get_version("/a", 1, PP) == DATA

    async def test_prune_keeps_the_newest_n(self):
        orch, _, ad = make()
        contents = [os.urandom(1500) for _ in range(4)]
        for c in contents:
            await orch.put("/f", c, PP)
        result = await orch.prune("/f", keep=2)
        assert result["removed_versions"] == 2 and result["freed_chunks"] >= 2
        assert [v["version"] for v in await orch.list_versions("/f")] == [3, 4]
        assert await orch.get("/f", PP) == contents[3]
        assert await orch.get_version("/f", 3, PP) == contents[2]
        with pytest.raises(FileNotFoundError):
            await orch.get_version("/f", 1, PP)

    async def test_prune_validation_and_noop(self):
        orch, _, _ = make()
        await orch.put("/f", b"x", PP)
        with pytest.raises(ValueError):
            await orch.prune("/f", keep=0)
        none = {"removed_versions": 0, "freed_chunks": 0, "pending_chunks": 0}
        assert await orch.prune("/f", keep=5) == none
        assert await orch.prune("/missing", keep=1) == none

    async def test_prune_never_removes_the_newest_version(self):
        orch, _, _ = make()
        for i in range(3):
            await orch.put("/f", f"v{i}".encode(), PP)
        await orch.prune("/f", keep=1)
        assert await orch.get("/f", PP) == b"v2"

    async def test_backend_failure_queues_the_chunks_instead_of_orphaning_them(self):
        orch, idx, ad = make()
        await orch.put("/f", DATA, PP)
        await orch.rm("/f")
        held = len(ad.store)
        ad.refuse_deletes = True
        assert await orch.purge("/f") is True
        assert idx.get_manifests_by_path("/f") == [] and len(ad.store) == held
        assert orch.pending_deletes() == held, "nothing is lost track of"
        assert (await orch.du())["pending_deletes"] == held
        ad.refuse_deletes = False
        await orch.recover()
        assert ad.store == {} and orch.pending_deletes() == 0

    async def test_prune_reports_chunks_a_backend_would_not_delete(self):
        orch, _, ad = make()
        for _ in range(3):
            await orch.put("/f", os.urandom(1500), PP)
        ad.refuse_deletes = True
        result = await orch.prune("/f", keep=1)
        assert result["removed_versions"] == 2 and result["pending_chunks"] >= 2 and result["freed_chunks"] == 0

    async def test_history_stats_count_what_purge_would_free(self):
        orch, idx, _ = make()
        await orch.put("/f", os.urandom(2000), PP)
        await orch.put("/f", os.urandom(2000), PP)
        assert (await orch.du())["history"]["versions"] == 1
        await orch.rm("/f")
        hist = (await orch.du())["history"]
        assert hist["versions"] == 2 and hist["chunk_count"] > 0 and hist["bytes"] > 0
        await orch.purge("/f")
        assert (await orch.du())["history"] == {"versions": 0, "chunk_count": 0, "bytes": 0}


@pytest.mark.asyncio
class TestMovesAndCopies:
    async def test_mv_of_a_deleted_path_fails(self):
        orch, _, _ = make()
        await orch.put("/a", b"x", PP)
        await orch.rm("/a")
        with pytest.raises(FileNotFoundError):
            await orch.mv("/a", "/b")
        with pytest.raises(FileNotFoundError):
            await orch.cp("/a", "/b")

    async def test_mv_onto_a_deleted_destination(self):
        orch, _, _ = make()
        await orch.put("/src", b"moved", PP)
        await orch.put("/dst", b"old", PP)
        await orch.rm("/dst")
        await orch.mv("/src", "/dst")
        assert await orch.get("/dst", PP) == b"moved"
        assert await orch.get_version("/dst", 1, PP) == b"old"
        assert [r["path"] for r in await orch.deleted()] == []

    async def test_new_file_after_delete_gets_a_higher_version(self):
        orch, _, _ = make()
        await orch.put("/f", b"a", PP)
        await orch.rm("/f")
        m = await orch.put("/f", b"b", PP)
        assert m.version == 3


@pytest.mark.asyncio
class TestModeSelection:
    async def test_default_is_purge(self):
        orch, idx, ad = make(rm_mode="purge")
        await orch.put("/f", DATA, PP)
        await orch.rm("/f")
        assert ad.store == {} and idx.get_manifests_by_path("/f") == []

    async def test_per_call_override_both_ways(self):
        orch, idx, ad = make(rm_mode="purge")
        await orch.put("/a", DATA, PP)
        await orch.rm("/a", mode="tombstone")
        assert ad.store and [r["path"] for r in await orch.deleted()] == ["/a"]
        orch2, idx2, ad2 = make(rm_mode="tombstone")
        await orch2.put("/b", DATA, PP)
        await orch2.rm("/b", mode="purge")
        assert ad2.store == {}

    async def test_configure_switches_a_running_orchestrator(self):
        orch, _, ad = make(rm_mode="purge")
        orch.configure(rm_mode="tombstone", block_size=2048)
        assert orch._rm_mode == "tombstone" and orch._block_size == 2048
        await orch.put("/f", DATA, PP)
        await orch.rm("/f")
        assert ad.store

    @pytest.mark.parametrize("bad", ["", "soft", None, 3])
    async def test_invalid_modes(self, bad):
        if bad is not None:
            with pytest.raises(ValueError):
                Orchestrator([MemAdapter()], Index(":memory:"), rm_mode=bad)
        orch, _, _ = make()
        await orch.put("/f", b"x", PP)
        if bad:
            with pytest.raises(ValueError):
                await orch.rm("/f", mode=bad)
        with pytest.raises(ValueError):
            orch.configure(rm_mode="nope")
        with pytest.raises(ValueError):
            orch.configure(block_size=0)

    async def test_all_versions_false_still_works_in_purge_mode(self):
        orch, _, _ = make(rm_mode="purge")
        await orch.put("/s", b"v1", PP)
        await orch.put("/s", b"v2", PP)
        await orch.rm("/s", all_versions=False)
        assert await orch.get("/s", PP) == b"v1"


class TestIndexQueries:
    def idx_with_deleted(self):
        idx = Index(":memory:")
        for path, parent in (("/a/live", "/a"), ("/a/gone", "/a"), ("/a/back", "/a")):
            idx.save_manifest(Manifest(path=path, parent_path=parent, version=1, original_size=7))
        idx.save_manifest(Manifest(path="/a/gone", parent_path="/a", version=2, file_type="tombstone"))
        idx.save_manifest(Manifest(path="/a/back", parent_path="/a", version=2, file_type="tombstone"))
        idx.save_manifest(Manifest(path="/a/back", parent_path="/a", version=3, original_size=9))
        return idx

    def test_every_listing_hides_a_tombstoned_path(self):
        idx = self.idx_with_deleted()
        assert idx.list_paths() == ["/a/back", "/a/live"]
        assert idx.list_children("/a") == ["/a/back", "/a/live"]
        assert [c["path"] for c in idx.list_children_with_metadata("/a")] == ["/a/back", "/a/live"]
        assert [c["path"] for c in idx.list_children_rich("/a")] == ["/a/back", "/a/live"]
        assert [e["path"] for e in idx.tree_query("/a")] == ["/a/back", "/a/live"]
        assert [s["path"] for s in idx.list_file_summaries()] == ["/a/back", "/a/live"]
        assert idx.list_paths_with_prefix("/a") == ["/a/back", "/a/live"]
        assert idx.du_stats()[1] == 2

    def test_get_manifest_by_path_hides_but_get_latest_shows(self):
        idx = self.idx_with_deleted()
        assert idx.get_manifest_by_path("/a/gone") is None
        assert idx.get_latest_manifest("/a/gone").file_type == "tombstone"
        assert idx.get_manifest_by_path("/a/back").version == 3

    def test_list_deleted(self):
        idx = self.idx_with_deleted()
        (row,) = idx.list_deleted()
        assert row["path"] == "/a/gone" and row["last_version"] == 1 and row["last_size"] == 7

    def test_prefix_search_is_literal(self):
        idx = Index(":memory:")
        for p in ("/my_docs/a", "/myXdocs/b", "/100%/c", "/100x/d", "/back\\slash/e"):
            idx.save_manifest(Manifest(path=p, parent_path="/"))
        assert idx.list_paths_with_prefix("/my_docs") == ["/my_docs/a"]
        assert idx.list_paths_with_prefix("/100%") == ["/100%/c"]
        assert idx.list_paths_with_prefix("%") == []
        assert idx.list_paths_with_prefix("_") == []
        assert idx.list_paths_with_prefix("/back\\") == ["/back\\slash/e"]

    def test_replace_chunk_location_moves_every_reference(self):
        from picard.manifest import BlockRecord, ChunkRecord
        idx = Index(":memory:")
        for mid in ("m1", "m2"):
            idx.save_manifest(Manifest(
                manifest_id=mid, path=f"/{mid}", parent_path="/",
                blocks=[BlockRecord(0, "d", 1, [ChunkRecord(0, "a", "old://1", size_bytes=5, digest="x")])]))
        with idx.write_lock, idx.connection:
            n = idx.replace_chunk_location("a", "old://1", "new://9", 11, "y")
        assert n == 2
        for mid in ("m1", "m2"):
            cr = idx.get_manifest(mid).blocks[0].chunks[0]
            assert (cr.location, cr.size_bytes, cr.digest) == ("new://9", 11, "y")


class TestConfig:
    def _write(self, tmp_path, body):
        p = tmp_path / "config.toml"
        p.write_text(body, encoding="utf-8")
        return p

    def test_default_and_parse(self, tmp_path):
        assert DEFAULT_RM_MODE == "purge" and PicardConfig().rm_mode == "purge"
        assert load_config(tmp_path / "none.toml").rm_mode == "purge"
        cfg = load_config(self._write(tmp_path, '[general]\nrm_mode = "tombstone"\n'))
        assert cfg.rm_mode == "tombstone"

    def test_invalid_value_rejected(self, tmp_path):
        with pytest.raises(ValueError, match="rm_mode"):
            load_config(self._write(tmp_path, '[general]\nrm_mode = "soft"\n'))

    def test_environment_overrides(self, monkeypatch):
        monkeypatch.setenv("PICARD_RM_MODE", "tombstone")
        assert rm_mode_setting(PicardConfig(rm_mode="purge")) == "tombstone"
        monkeypatch.setenv("PICARD_RM_MODE", "garbage")
        assert rm_mode_setting(PicardConfig(rm_mode="purge")) == "purge"

    def test_orchestrator_options_carry_every_setting(self, monkeypatch):
        monkeypatch.delenv("PICARD_RM_MODE", raising=False)
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        cfg = PicardConfig(block_size=4096, block_kdf="per-block", rm_mode="tombstone")
        assert orchestrator_options(cfg) == {
            "block_size": 4096, "per_file_kdf": False, "rm_mode": "tombstone"}

    def test_unreadable_config_falls_back_to_defaults(self, monkeypatch, tmp_path):
        monkeypatch.delenv("PICARD_RM_MODE", raising=False)
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        bad = self._write(tmp_path, '[general]\nblock_size = 5\n')
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", bad)
        assert orchestrator_options() == {
            "block_size": 65536, "per_file_kdf": True, "rm_mode": "purge"}

    def test_cli_builds_the_orchestrator_from_the_config(self, tmp_path, monkeypatch):
        """block_size used to be ignored by every entry point."""
        from picard import cli
        cfg = self._write(tmp_path, '[general]\nblock_size = 4096\nrm_mode = "tombstone"\n'
                                    'block_kdf = "per-block"\n')
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", cfg)
        monkeypatch.delenv("PICARD_RM_MODE", raising=False)
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "idx.db")
        assert orch._block_size == 4096
        assert orch._rm_mode == "tombstone"
        assert orch._per_file_kdf is False


@pytest.mark.asyncio
class TestDashboardApi:
    @pytest.fixture
    def cfg_path(self, tmp_path, monkeypatch):
        path = tmp_path / "config.toml"
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", path)
        monkeypatch.setattr("picard.web.DEFAULT_CONFIG_PATH", path)
        monkeypatch.delenv("PICARD_RM_MODE", raising=False)
        monkeypatch.delenv("PICARD_BLOCK_KDF", raising=False)
        return path

    @pytest.fixture
    def api(self):
        transport = httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40003))
        return httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8471",
            headers={"X-Picard-Token": web._AUTH_TOKEN, "Origin": "http://127.0.0.1:8471"},
        )

    async def test_config_roundtrip(self, api, cfg_path):
        assert (await api.get("/api/config")).json()["rm_mode"] == "purge"
        assert (await api.post("/api/config", json={"rm_mode": "tombstone"})).status_code == 200
        assert 'rm_mode = "tombstone"' in cfg_path.read_text(encoding="utf-8")
        assert (await api.get("/api/config")).json()["rm_mode"] == "tombstone"

    @pytest.mark.parametrize("bad", ["soft", "", None, 5, ["purge"]])
    async def test_config_rejects_bad_modes(self, api, cfg_path, bad):
        assert (await api.post("/api/config", json={"rm_mode": bad})).status_code == 400

    @pytest.mark.parametrize("bad", [0, 1023, 64 * 1024 * 1024 + 1, "abc", None, -5])
    async def test_block_size_is_validated_before_it_can_break_the_config(self, api, cfg_path, bad):
        r = await api.post("/api/config", json={"block_size": bad})
        assert r.status_code == 400
        assert not cfg_path.exists() or load_config(cfg_path).block_size >= 1024

    async def test_saved_settings_apply_to_the_running_orchestrator(self, api, cfg_path, monkeypatch):
        orch, _, _ = make(rm_mode="purge")
        monkeypatch.setattr(web, "_orch", orch)
        await api.post("/api/config", json={"rm_mode": "tombstone", "block_size": 8192,
                                            "block_kdf": "per-block"})
        assert (orch._rm_mode, orch._block_size, orch._per_file_kdf) == ("tombstone", 8192, False)

    async def test_delete_list_restore_purge_endpoints(self, api, cfg_path, monkeypatch):
        orch, _, ad = make(rm_mode="tombstone")
        monkeypatch.setattr(web, "_orch", orch)
        await orch.put("/f.txt", b"hello", PP)

        r = await api.delete("/api/fs/rm", params={"path": "/f.txt"})
        assert r.status_code == 200 and r.json() == {"deleted": True, "path": "/f.txt", "mode": "tombstone", "pending_deletes": 0}
        rows = (await api.get("/api/fs/deleted")).json()
        assert [x["path"] for x in rows] == ["/f.txt"] and rows[0]["last_version"] == 1

        r = await api.post("/api/fs/undelete", json={"path": "/f.txt"})
        assert r.status_code == 200 and r.json()["version"] == 1
        assert await orch.get("/f.txt", PP) == b"hello"
        assert (await api.get("/api/fs/deleted")).json() == []
        assert (await api.post("/api/fs/undelete", json={"path": "/f.txt"})).status_code == 409
        assert (await api.post("/api/fs/undelete", json={"path": "/nope"})).status_code == 404
        assert (await api.post("/api/fs/undelete", json={})).status_code == 400

        await api.delete("/api/fs/rm", params={"path": "/f.txt"})
        r = await api.delete("/api/fs/purge", params={"path": "/f.txt"})
        assert r.status_code == 200 and ad.store == {}
        assert (await api.delete("/api/fs/purge", params={"path": "/f.txt"})).status_code == 404

    async def test_per_request_mode(self, api, cfg_path, monkeypatch):
        orch, _, ad = make(rm_mode="tombstone")
        monkeypatch.setattr(web, "_orch", orch)
        await orch.put("/g", b"x", PP)
        r = await api.delete("/api/fs/rm", params={"path": "/g", "mode": "purge"})
        assert r.json()["mode"] == "purge" and ad.store == {}
        assert (await api.delete("/api/fs/rm", params={"path": "/g", "mode": "soft"})).status_code == 400

    async def test_endpoints_need_an_orchestrator_and_auth(self, api, cfg_path, monkeypatch):
        monkeypatch.setattr(web, "_orch", None)
        assert (await api.get("/api/fs/deleted")).status_code == 503
        anon = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=web.app, client=("127.0.0.1", 40004)),
            base_url="http://127.0.0.1:8471", headers={"Origin": "http://127.0.0.1:8471"})
        assert (await anon.get("/api/fs/deleted")).status_code == 401
        assert (await anon.post("/api/fs/undelete", json={"path": "/x"})).status_code == 401


class TestCli:
    def _setup(self, tmp_path, monkeypatch):
        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.delenv("PICARD_RM_MODE", raising=False)
        store, db = tmp_path / "chunks", tmp_path / "idx.db"
        orch = cli._make_orchestrator(store, db)
        return cli, orch, ["--store", str(store), "--db", str(db)]

    def test_keep_history_trash_undelete_purge_prune(self, tmp_path, monkeypatch):
        cli, orch, flags = self._setup(tmp_path, monkeypatch)
        asyncio.run(orch.put("/doc", b"one", PP))
        asyncio.run(orch.put("/doc", b"two", PP))
        orch._index.close()
        run = CliRunner().invoke

        r = run(cli.app, ["rm", "/doc", "--keep-history", *flags])
        assert r.exit_code == 0 and "undelete" in r.output
        r = run(cli.app, ["trash", *flags])
        assert "/doc" in r.output and "v2" in r.output
        r = run(cli.app, ["undelete", "/doc", *flags])
        assert r.exit_code == 0 and "version 2" in r.output
        assert run(cli.app, ["undelete", "/doc", *flags]).exit_code == 1
        r = run(cli.app, ["prune", "/doc", "--keep", "1", *flags])
        assert r.exit_code == 0 and "removed 1 versions" in r.output
        run(cli.app, ["rm", "/doc", "--keep-history", *flags])
        r = run(cli.app, ["purge", "/doc", *flags])
        assert r.exit_code == 0 and "purged" in r.output
        assert "nothing deleted" in run(cli.app, ["trash", *flags]).output
        assert run(cli.app, ["purge", "/doc", *flags]).exit_code == 1

    def test_plain_rm_follows_the_default_and_flags_conflict(self, tmp_path, monkeypatch):
        cli, orch, flags = self._setup(tmp_path, monkeypatch)
        asyncio.run(orch.put("/a", b"x", PP))
        orch._index.close()
        run = CliRunner().invoke
        assert run(cli.app, ["rm", "/a", "--keep-history", "--purge", *flags]).exit_code == 2
        r = run(cli.app, ["rm", "/a", *flags])
        assert r.exit_code == 0 and "undelete" not in r.output
        assert "nothing deleted" in run(cli.app, ["trash", *flags]).output
        assert run(cli.app, ["rm", "/a", *flags]).exit_code == 1

    def test_environment_default_is_honoured(self, tmp_path, monkeypatch):
        cli, orch, flags = self._setup(tmp_path, monkeypatch)
        asyncio.run(orch.put("/a", b"x", PP))
        orch._index.close()
        monkeypatch.setenv("PICARD_RM_MODE", "tombstone")
        r = CliRunner().invoke(cli.app, ["rm", "/a", *flags])
        assert "undelete" in r.output
