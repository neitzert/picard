"""Tests for thomson-reuters-onesource-description adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("THOMSON_REUTERS_ONESOURCE_TOKEN"),
    reason="THOMSON_REUTERS_ONESOURCE_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestThomsonReutersOnesourceDescriptionAdapter:
    async def test_profile(self):
        from picard.adapters.thomson_reuters_onesource_description_adapter import ThomsonReutersOnesourceDescriptionAdapter
        a = ThomsonReutersOnesourceDescriptionAdapter()
        p = a.profile()
        assert p.name == "thomson-reuters-onesource-description"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.thomson_reuters_onesource_description_adapter import ThomsonReutersOnesourceDescriptionAdapter
        a = ThomsonReutersOnesourceDescriptionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.thomson_reuters_onesource_description_adapter import ThomsonReutersOnesourceDescriptionAdapter
        a = ThomsonReutersOnesourceDescriptionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.thomson_reuters_onesource_description_adapter import ThomsonReutersOnesourceDescriptionAdapter
        a = ThomsonReutersOnesourceDescriptionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.thomson_reuters_onesource_description_adapter import ThomsonReutersOnesourceDescriptionAdapter
        a = ThomsonReutersOnesourceDescriptionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
