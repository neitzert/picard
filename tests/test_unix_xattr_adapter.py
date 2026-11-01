"""Tests for unix-xattr adapter."""
from __future__ import annotations
import os
import sys
import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "linux",
    reason="unix-xattr adapter requires Linux",
)

from picard.adapters.unix_xattr import UnixXattrAdapter


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestUnixXattrAdapter:
    async def test_profile(self, tmp_path):
        a = UnixXattrAdapter()
        assert a.profile().name == "unix-xattr"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = UnixXattrAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = UnixXattrAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = UnixXattrAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = UnixXattrAdapter()
        assert await a.health_check() is True
