"""Tests for the ChromaDB adapter -- no external service required."""

from __future__ import annotations

import pytest

pytest.importorskip("chromadb")

from picard.adapters.base import StoredChunkRef
from picard.adapters.chromadb_adapter import ChromaDBAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"chroma-payload",
    ).encode()


@pytest.fixture
def adapter(tmp_path):
    a = ChromaDBAdapter(path=str(tmp_path / "chromadb"))
    yield a
    import asyncio
    asyncio.get_event_loop().run_until_complete(a.close())


@pytest.mark.asyncio
class TestChromaDBAdapter:
    async def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "chromadb"
        assert p.persistent is True
        assert p.ordered is False

    async def test_round_trip(self, adapter):
        enc = _encoded("mtest", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert ref.adapter_name == "chromadb"
        result = await adapter.read_chunk(ref)
        assert result == enc

    async def test_upsert(self, adapter):
        enc = _encoded("mupsert", 0, 0)
        await adapter.write_chunk(enc)
        ref = await adapter.write_chunk(enc)
        result = await adapter.read_chunk(ref)
        assert result == enc

    async def test_delete(self, adapter):
        enc = _encoded("mdel", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert await adapter.delete_chunk(ref)
        with pytest.raises(ValueError):
            await adapter.read_chunk(ref)

    async def test_list_chunks(self, adapter):
        for i in range(3):
            await adapter.write_chunk(_encoded("mlist", 0, i))
        refs = await adapter.list_chunks("mlist")
        assert len(refs) == 3

    async def test_health_check(self, adapter):
        assert await adapter.health_check()
