"""Tests for the arXiv comment adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.arxiv_comment_adapter import ArxivCommentAdapter

LIVE = pytest.mark.skipif(not os.getenv("ARXIV_API_KEY"), reason="ARXIV_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestArxivCommentAdapter:
    async def test_profile(self):
        p = ArxivCommentAdapter().profile()
        assert p.name == "arxiv-comment"

    async def test_write_read(self):
        a = ArxivCommentAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = ArxivCommentAdapter()
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="arxiv-comment", location='{"chunk_id":"x"}'))

    async def test_delete(self):
        a = ArxivCommentAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = ArxivCommentAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await ArxivCommentAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = ArxivCommentAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
