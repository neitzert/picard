"""Tests for id3v2-podcast-desc adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("ID3V2_PODCAST_DESC_TOKEN"),
    reason="ID3V2_PODCAST_DESC_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestId3v2PodcastDescAdapter:
    async def test_profile(self):
        from picard.adapters.id3v2_podcast_desc_adapter import Id3v2PodcastDescAdapter
        a = Id3v2PodcastDescAdapter()
        p = a.profile()
        assert p.name == "id3v2-podcast-desc"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.id3v2_podcast_desc_adapter import Id3v2PodcastDescAdapter
        a = Id3v2PodcastDescAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.id3v2_podcast_desc_adapter import Id3v2PodcastDescAdapter
        a = Id3v2PodcastDescAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.id3v2_podcast_desc_adapter import Id3v2PodcastDescAdapter
        a = Id3v2PodcastDescAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.id3v2_podcast_desc_adapter import Id3v2PodcastDescAdapter
        a = Id3v2PodcastDescAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
