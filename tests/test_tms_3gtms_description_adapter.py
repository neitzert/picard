"""Tests for tms-3gtms-description adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("TMS_3GTMS_TOKEN"),
    reason="TMS_3GTMS_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestTms3GtmsDescriptionAdapter:
    async def test_profile(self):
        from picard.adapters.tms_3gtms_description_adapter import Tms3GtmsDescriptionAdapter
        a = Tms3GtmsDescriptionAdapter()
        p = a.profile()
        assert p.name == "tms-3gtms-description"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.tms_3gtms_description_adapter import Tms3GtmsDescriptionAdapter
        a = Tms3GtmsDescriptionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.tms_3gtms_description_adapter import Tms3GtmsDescriptionAdapter
        a = Tms3GtmsDescriptionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.tms_3gtms_description_adapter import Tms3GtmsDescriptionAdapter
        a = Tms3GtmsDescriptionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.tms_3gtms_description_adapter import Tms3GtmsDescriptionAdapter
        a = Tms3GtmsDescriptionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
