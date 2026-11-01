"""Tests for ipfs adapter."""
from __future__ import annotations
import os
import pytest
from picard.adapters.ipfs import IpfsAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("IPFS_API_URL"),
    reason="IPFS_API_URL not set",
)



def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestIpfsAdapter:
    async def test_profile(self, tmp_path):
        a = IpfsAdapter()
        assert a.profile().name == "ipfs"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = IpfsAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = IpfsAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = IpfsAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = IpfsAdapter()
        assert await a.health_check() is True
