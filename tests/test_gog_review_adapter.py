"""Tests for the GOG review adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.gog_review_adapter import GogReviewAdapter

LIVE = pytest.mark.skipif(not os.getenv("GOG_CREDENTIALS"), reason="GOG_CREDENTIALS not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestGogReviewAdapter:
    async def test_profile(self):
        a = GogReviewAdapter()
        p = a.profile()
        assert p.name == "gog-review"
        assert p.max_chunk_bytes > 0

    async def test_write_read_roundtrip(self):
        a = GogReviewAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "gog-review"
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = GogReviewAdapter()
        ref = StoredChunkRef(adapter_name="gog-review", location='{"chunk_id": "x"}')
        with pytest.raises(KeyError):
            await a.read_chunk(ref)

    async def test_delete(self):
        a = GogReviewAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list(self):
        a = GogReviewAdapter()
        await a.write_chunk(_enc("target"))
        await a.write_chunk(_enc("other"))
        refs = await a.list_chunks("target")
        assert len(refs) == 1

    async def test_health(self):
        assert await GogReviewAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = GogReviewAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
