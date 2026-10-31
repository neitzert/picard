"""Tests for the LMDB adapter -- Linux/macOS only, no external service."""

from __future__ import annotations

import sys

import pytest

if sys.platform == "win32":
    pytest.skip("lmdb_adapter requires Linux or macOS", allow_module_level=True)

pytest.importorskip("lmdb")

from picard.adapters.base import StoredChunkRef
from picard.adapters.lmdb_adapter import LMDBAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"lmdb-payload",
    ).encode()


@pytest.fixture
def adapter(tmp_path):
    a = LMDBAdapter(path=str(tmp_path / "picard_lmdb"))
    yield a
    import asyncio
    asyncio.get_event_loop().run_until_complete(a.close())


@pytest.mark.asyncio
class TestLMDBAdapter:
    async def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "lmdb"
        assert p.persistent is True
        assert p.ordered is False

    async def test_round_trip(self, adapter):
        enc = _encoded("mtest", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert ref.adapter_name == "lmdb"
        result = await adapter.read_chunk(ref)
        assert result == enc

    async def test_delete(self, adapter):
        enc = _encoded("mdel", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert await adapter.delete_chunk(ref)
        with pytest.raises(ValueError):
            await adapter.read_chunk(ref)

    async def test_list_chunks(self, adapter):
        for i in range(4):
            await adapter.write_chunk(_encoded("mlist", 0, i))
        await adapter.write_chunk(_encoded("other", 0, 0))
        refs = await adapter.list_chunks("mlist")
        assert len(refs) == 4

    async def test_health_check(self, adapter):
        assert await adapter.health_check()
