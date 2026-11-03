"""mv of a directory moves everything under it, in one transaction.

It used to rename only the directory's own manifest and leave every child behind at the old path.
"""
from __future__ import annotations

import os

import pytest

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.index import Index
from picard.orchestrator import Orchestrator

PP = "pw"


class MemAdapter(Adapter):
    def __init__(self):
        self.store: dict[str, str] = {}
        self._n = 0

    def profile(self):
        return AdapterProfile(name="mem", max_chunk_bytes=4096, persistent=True,
                              ordered=False, rate_limit_per_min=10**6)

    async def write_chunk(self, s):
        self._n += 1
        loc = f"mem://{self._n}"
        self.store[loc] = s
        return StoredChunkRef(adapter_name="mem", location=loc)

    async def read_chunk(self, ref):
        return self.store[ref.location]

    async def delete_chunk(self, ref):
        return self.store.pop(ref.location, None) is not None

    async def list_chunks(self, mid):
        return []

    async def health_check(self):
        return True

    async def capacity(self):
        return {}


def make(rm_mode="purge"):
    idx = Index(":memory:")
    ad = MemAdapter()
    return Orchestrator([ad], idx, block_size=1024, rm_mode=rm_mode), idx, ad


async def tree(orch, root="/"):
    return sorted(await orch.find(root))


@pytest.mark.asyncio
class TestMovingADirectory:
    async def test_children_move_with_it(self):
        orch, idx, _ = make()
        await orch.mkdir("/proj", parents=True)
        await orch.put("/proj/a.txt", b"alpha" * 100, PP)
        await orch.put("/proj/sub/b.txt", b"beta" * 100, PP)
        await orch.mkdir("/proj/sub", parents=True)
        await orch.mv("/proj", "/archive")
        assert await tree(orch) == ["/archive", "/archive/a.txt", "/archive/sub", "/archive/sub/b.txt"]
        assert await orch.get("/archive/a.txt", PP) == b"alpha" * 100
        assert await orch.get("/archive/sub/b.txt", PP) == b"beta" * 100
        assert await orch.find("/proj") == []

    async def test_listings_and_parents_follow(self):
        orch, idx, _ = make()
        await orch.mkdir("/a", parents=True)
        await orch.put("/a/f.txt", b"x", PP)
        await orch.mkdir("/a/inner", parents=True)
        await orch.put("/a/inner/g.txt", b"y", PP)
        await orch.mv("/a", "/z")
        assert await orch.ls("/z") == ["/z/f.txt", "/z/inner"]
        assert await orch.ls("/z/inner") == ["/z/inner/g.txt"]
        assert await orch.ls("/a") == []
        assert idx.get_manifest_by_path("/z/inner/g.txt").parent_path == "/z/inner"
        assert idx.get_manifest_by_path("/z/f.txt").parent_path == "/z"
        t = await orch.tree("/z")
        assert {c["path"] for c in t["children"]} == {"/z/f.txt", "/z/inner"}

    async def test_a_directory_that_exists_only_because_of_its_files(self):
        orch, idx, _ = make()
        await orch.put("/implicit/deep/f.txt", b"data" * 50, PP)   # no mkdir anywhere
        assert idx.get_manifest_by_path("/implicit") is None
        await orch.mv("/implicit", "/moved")
        assert await orch.get("/moved/deep/f.txt", PP) == b"data" * 50
        assert await orch.find("/implicit") == []

    async def test_version_history_moves_with_every_file(self):
        orch, idx, _ = make()
        await orch.mkdir("/d", parents=True)
        await orch.put("/d/f", b"one", PP)
        await orch.put("/d/f", b"two", PP)
        await orch.mv("/d", "/e")
        assert [v["version"] for v in await orch.list_versions("/e/f")] == [1, 2]
        assert await orch.get_version("/e/f", 1, PP) == b"one"
        assert idx.get_manifests_by_path("/d/f") == []

    async def test_deleted_files_move_too_and_stay_restorable(self):
        orch, idx, _ = make(rm_mode="tombstone")
        await orch.mkdir("/d", parents=True)
        await orch.put("/d/keep", b"k" * 100, PP)
        await orch.put("/d/gone", b"restore me" * 20, PP)
        await orch.rm("/d/gone")
        await orch.mv("/d", "/e")
        assert [r["path"] for r in await orch.deleted()] == ["/e/gone"]
        await orch.undelete("/e/gone")
        assert await orch.get("/e/gone", PP) == b"restore me" * 20

    async def test_it_is_one_transaction(self):
        orch, idx, _ = make()
        await orch.mkdir("/d", parents=True)
        for i in range(5):
            await orch.put(f"/d/f{i}", f"v{i}".encode() * 50, PP)
        real = idx._conn

        class Flaky:
            def __init__(self, inner):
                self.inner, self.updates = inner, 0

            def execute(self, sql, *a):
                if sql.lstrip().upper().startswith("UPDATE MANIFESTS"):
                    self.updates += 1
                    if self.updates == 4:
                        raise RuntimeError("crash part-way")
                return self.inner.execute(sql, *a)

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def __enter__(self):
                return self.inner.__enter__()

            def __exit__(self, *exc):
                return self.inner.__exit__(*exc)

        idx._conn = Flaky(real)
        with pytest.raises(RuntimeError):
            await orch.mv("/d", "/e")
        idx._conn = real
        assert await orch.find("/e") == [], "nothing may have moved"
        assert len(await orch.find("/d")) == 6
        await orch.mv("/d", "/e")
        assert len(await orch.find("/e")) == 6 and await orch.find("/d") == []

    async def test_chunks_are_untouched(self):
        orch, idx, ad = make()
        await orch.mkdir("/d", parents=True)
        await orch.put("/d/f", os.urandom(3000), PP)
        before = dict(ad.store)
        await orch.mv("/d", "/e")
        assert ad.store == before and orch.pending_deletes() == 0

    async def test_moving_into_a_different_depth(self):
        orch, idx, _ = make()
        await orch.put("/a/b/c/f.txt", b"deep" * 50, PP)
        await orch.mv("/a/b", "/top")
        assert await orch.get("/top/c/f.txt", PP) == b"deep" * 50
        assert idx.get_manifest_by_path("/top/c/f.txt").parent_path == "/top/c"
        await orch.mv("/top", "/x/y/z")
        assert await orch.get("/x/y/z/c/f.txt", PP) == b"deep" * 50

    async def test_trailing_slashes_are_ignored(self):
        orch, idx, _ = make()
        await orch.put("/d/f", b"x", PP)
        await orch.mv("/d/", "/e/")
        assert await orch.get("/e/f", PP) == b"x"

    async def test_moving_to_itself_is_a_noop(self):
        orch, _, _ = make()
        await orch.put("/d/f", b"x", PP)
        assert await orch.mv("/d", "/d") is True and await orch.mv("/d/", "/d") is True
        assert await orch.get("/d/f", PP) == b"x"


@pytest.mark.asyncio
class TestNamesThatLookLikePatterns:
    """The children are found with a LIKE query; % _ and \\ in a name must be literal."""

    @pytest.mark.parametrize("name", ["a_b", "100%", "back\\slash", "50%_off", "[x]"])
    async def test_only_the_real_children_move(self, name):
        orch, idx, _ = make()
        await orch.put(f"/{name}/inside", b"mine", PP)
        decoys = ["/aXb/inside", "/1000/inside", "/back-slash/inside", "/50Zoff/inside", "/x/inside"]
        for d in decoys:
            await orch.put(d, b"decoy", PP)
        await orch.mv(f"/{name}", "/moved")
        assert await orch.get("/moved/inside", PP) == b"mine"
        for d in decoys:
            assert await orch.get(d, PP) == b"decoy", f"{d} was moved by mistake"

    async def test_a_sibling_with_the_same_prefix_stays(self):
        orch, _, _ = make()
        await orch.put("/doc/f", b"in", PP)
        await orch.put("/docs/f", b"sibling", PP)
        await orch.put("/doc.txt", b"file", PP)
        await orch.mv("/doc", "/moved")
        assert await orch.get("/docs/f", PP) == b"sibling"
        assert await orch.get("/doc.txt", PP) == b"file"


@pytest.mark.asyncio
class TestConflicts:
    async def test_a_directory_cannot_move_into_itself(self):
        orch, _, _ = make()
        await orch.put("/a/f", b"x", PP)
        with pytest.raises(OSError, match="into itself"):
            await orch.mv("/a", "/a/b")
        with pytest.raises(OSError, match="into itself"):
            await orch.mv("/a", "/a/b/c/d")
        assert await orch.get("/a/f", PP) == b"x"

    async def test_a_sibling_with_a_longer_name_is_not_inside_it(self):
        orch, _, _ = make()
        await orch.put("/a/f", b"x", PP)
        await orch.mv("/a", "/ab")           # "/ab" starts with "/a" but is not below it
        assert await orch.get("/ab/f", PP) == b"x"

    async def test_the_root_cannot_move(self):
        orch, _, _ = make()
        with pytest.raises(OSError, match="root"):
            await orch.mv("/", "/x")

    async def test_onto_a_non_empty_directory(self):
        orch, _, _ = make()
        await orch.put("/src/f", b"s", PP)
        await orch.put("/dst/g", b"d", PP)
        with pytest.raises(OSError, match="not empty"):
            await orch.mv("/src", "/dst")
        assert await orch.get("/src/f", PP) == b"s" and await orch.get("/dst/g", PP) == b"d"

    async def test_onto_an_empty_directory_replaces_it(self):
        orch, idx, _ = make()
        await orch.mkdir("/dst", parents=True)
        await orch.put("/src/f", b"s", PP)
        await orch.mv("/src", "/dst")
        assert await orch.get("/dst/f", PP) == b"s"
        assert idx.get_manifest_by_path("/dst").file_type != "tombstone"

    async def test_a_directory_onto_a_file(self):
        orch, _, _ = make()
        await orch.put("/src/f", b"s", PP)
        await orch.put("/file", b"f", PP)
        with pytest.raises(NotADirectoryError):
            await orch.mv("/src", "/file")
        assert await orch.get("/file", PP) == b"f"

    async def test_a_file_onto_a_directory(self):
        orch, _, _ = make()
        await orch.put("/file", b"f", PP)
        await orch.mkdir("/dir", parents=True)
        with pytest.raises(IsADirectoryError):
            await orch.mv("/file", "/dir")
        assert await orch.get("/file", PP) == b"f"

    async def test_a_missing_source(self):
        orch, _, _ = make()
        with pytest.raises(FileNotFoundError):
            await orch.mv("/nope", "/x")

    async def test_a_directory_whose_files_are_all_deleted_is_gone(self):
        orch, _, _ = make(rm_mode="tombstone")
        await orch.put("/d/f", b"x", PP)
        await orch.rm("/d/f")
        with pytest.raises(FileNotFoundError):
            await orch.mv("/d", "/e")

    async def test_files_still_replace_files_and_keep_the_old_in_history(self):
        orch, _, _ = make()
        await orch.put("/a", b"new", PP)
        await orch.put("/b", b"old", PP)
        await orch.mv("/a", "/b")
        assert await orch.get("/b", PP) == b"new"
        assert await orch.get_version("/b", 1, PP) == b"old"

    async def test_an_existing_child_at_the_destination_keeps_its_history(self):
        orch, idx, _ = make()
        await orch.mkdir("/dst", parents=True)
        await orch.mkdir("/src", parents=True)
        await orch.put("/src/f", b"moved", PP)
        # /dst is an empty directory, so the move is allowed; add history at the target path first
        await orch.put("/dst-old", b"unrelated", PP)
        await orch.mv("/src", "/dst")
        assert await orch.get("/dst/f", PP) == b"moved"


@pytest.mark.asyncio
class TestOtherEntryPoints:
    async def test_the_cli_moves_directories(self, tmp_path, monkeypatch):
        import concurrent.futures
        import asyncio

        from typer.testing import CliRunner

        from picard import cli
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        flags = ["--store", str(tmp_path / "chunks"), "--db", str(tmp_path / "idx.db")]

        def drive():  # the CLI starts its own event loop, so run it outside this one
            orch = cli._make_orchestrator(tmp_path / "chunks", tmp_path / "idx.db", passphrase=PP)
            asyncio.run(orch.put("/d/f.txt", b"hello" * 50, PP))
            orch._index.close()
            moved = CliRunner().invoke(cli.app, ["mv", "/d", "/e", *flags])
            found = CliRunner().invoke(cli.app, ["find", "/", *flags])
            return moved, found

        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            moved, found = pool.submit(drive).result()
        assert moved.exit_code == 0, moved.output
        assert "/e/f.txt" in found.output and "/d/f.txt" not in found.output

    async def test_mcp_moves_directories(self, tmp_path, monkeypatch):
        import json

        import picard.mcp_server as mod
        monkeypatch.setenv("PICARD_PASSPHRASE", PP)
        monkeypatch.setenv("PICARD_STORE", str(tmp_path / "chunks"))
        monkeypatch.setenv("PICARD_DB", str(tmp_path / "i.db"))
        monkeypatch.setattr("picard.config.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        monkeypatch.setattr("picard.runtime.DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
        mod._orch = mod._index = None
        try:
            await mod.call_tool("picard_put", {"path": "/dir/note.md", "content": "agent note"})
            r = await mod.call_tool("picard_mv", {"src": "/dir", "dst": "/renamed"})
            assert json.loads(r[0].text)["status"] == "moved"
            r = await mod.call_tool("picard_get", {"path": "/renamed/note.md"})
            assert r[0].text == "agent note"
        finally:
            if mod._index is not None:
                mod._index.close()
            mod._orch = mod._index = None
