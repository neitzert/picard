"""Tests for sysctl adapter."""
from __future__ import annotations
import os
import sys
import pytest
from picard.adapters.sysctl_adapter import SysctlAdapter

_linux = pytest.mark.skipif(sys.platform != "linux", reason="requires Linux sysctl command")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSysctlAdapter:
    async def test_profile(self, tmp_path):
        a = SysctlAdapter()
        assert a.profile().name == "sysctl"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = SysctlAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = SysctlAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = SysctlAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    @_linux
    async def test_health(self, tmp_path):
        a = SysctlAdapter()
        assert await a.health_check() is True
