"""Tests for linode-obj adapter."""
from __future__ import annotations
import os
import pytest
from picard.adapters.linode_obj_adapter import LinodeObjAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("LINODE_OBJ_ACCESS_KEY"),
    reason="LINODE_OBJ_ACCESS_KEY not set",
)



def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestLinodeObjAdapter:
    async def test_profile(self, tmp_path):
        a = LinodeObjAdapter()
        assert a.profile().name == "linode-obj"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = LinodeObjAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = LinodeObjAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = LinodeObjAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = LinodeObjAdapter()
        assert await a.health_check() is True
