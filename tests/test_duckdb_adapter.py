"""Tests for the DuckDB adapter -- no external service required."""

from __future__ import annotations

import pytest

pytest.importorskip("duckdb")

from picard.adapters.base import StoredChunkRef
from picard.adapters.duckdb_adapter import DuckDBAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"duck-payload",
    ).encode()


@pytest.fixture
def adapter(tmp_path):
    a = DuckDBAdapter(path=str(tmp_path / "test.duckdb"))
    yield a
    import asyncio
    asyncio.get_event_loop().run_until_complete(a.close())


@pytest.mark.asyncio
class TestDuckDBAdapter:
    async def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "duckdb"
        assert p.persistent is True
        assert p.ordered is False

    async def test_round_trip(self, adapter):
        enc = _encoded("mtest", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert ref.adapter_name == "duckdb"
        result = await adapter.read_chunk(ref)
        assert result == enc

    async def test_overwrite(self, adapter):
        enc1 = _encoded("mover", 0, 0)
        enc2 = _encoded("mover", 0, 0)
        # enc1 == enc2 same coords, just write twice
        await adapter.write_chunk(enc1)
        ref = await adapter.write_chunk(enc2)
        result = await adapter.read_chunk(ref)
        assert result == enc2

    async def test_delete(self, adapter):
        enc = _encoded("mdel", 0, 0)
        ref = await adapter.write_chunk(enc)
        assert await adapter.delete_chunk(ref)
        with pytest.raises(ValueError):
            await adapter.read_chunk(ref)

    async def test_list_chunks(self, adapter):
        for i in range(3):
            await adapter.write_chunk(_encoded("mlist", 0, i))
        await adapter.write_chunk(_encoded("other", 0, 0))
        refs = await adapter.list_chunks("mlist")
        assert len(refs) == 3
        assert all(r.adapter_name == "duckdb" for r in refs)

    async def test_health_check(self, adapter):
        assert await adapter.health_check()

    async def test_read_missing(self, adapter):
        ref = StoredChunkRef(
            adapter_name="duckdb",
            location='{"manifest_id": "nope", "block_index": 0, "chunk_index": 99}',
        )
        with pytest.raises(ValueError):
            await adapter.read_chunk(ref)
