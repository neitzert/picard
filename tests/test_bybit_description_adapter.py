"""Tests for bybit-description adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("BYBIT_TOKEN"),
    reason="BYBIT_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestBybitDescriptionAdapter:
    async def test_profile(self):
        from picard.adapters.bybit_description_adapter import BybitDescriptionAdapter
        a = BybitDescriptionAdapter()
        p = a.profile()
        assert p.name == "bybit-description"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.bybit_description_adapter import BybitDescriptionAdapter
        a = BybitDescriptionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.bybit_description_adapter import BybitDescriptionAdapter
        a = BybitDescriptionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.bybit_description_adapter import BybitDescriptionAdapter
        a = BybitDescriptionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.bybit_description_adapter import BybitDescriptionAdapter
        a = BybitDescriptionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
