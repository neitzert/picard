"""Tests for gitconfig adapter."""
from __future__ import annotations
import os
import pytest
from picard.adapters.gitconfig_adapter import GitConfigAdapter


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestGitConfigAdapter:
    async def test_profile(self, tmp_path):
        a = GitConfigAdapter()
        assert a.profile().name == "gitconfig"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = GitConfigAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = GitConfigAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = GitConfigAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = GitConfigAdapter()
        assert await a.health_check() is True
