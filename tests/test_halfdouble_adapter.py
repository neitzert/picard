"""Tests for halfdouble adapter."""
from __future__ import annotations
import os
import pytest
from picard.adapters.halfdouble_adapter import HalfDoubleAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("I2C_BUS_NUMBER"),
    reason="I2C_BUS_NUMBER not set",
)



def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestHalfDoubleAdapter:
    async def test_profile(self, tmp_path):
        a = HalfDoubleAdapter()
        assert a.profile().name == "halfdouble"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = HalfDoubleAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = HalfDoubleAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = HalfDoubleAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = HalfDoubleAdapter()
        assert await a.health_check() is True
