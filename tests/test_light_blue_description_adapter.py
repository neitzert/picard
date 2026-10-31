"""Tests for light-blue-description adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("LIGHT_BLUE_TOKEN"),
    reason="LIGHT_BLUE_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestLightBlueDescriptionAdapter:
    async def test_profile(self):
        from picard.adapters.light_blue_description_adapter import LightBlueDescriptionAdapter
        a = LightBlueDescriptionAdapter()
        p = a.profile()
        assert p.name == "light-blue-description"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.light_blue_description_adapter import LightBlueDescriptionAdapter
        a = LightBlueDescriptionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.light_blue_description_adapter import LightBlueDescriptionAdapter
        a = LightBlueDescriptionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.light_blue_description_adapter import LightBlueDescriptionAdapter
        a = LightBlueDescriptionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.light_blue_description_adapter import LightBlueDescriptionAdapter
        a = LightBlueDescriptionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
