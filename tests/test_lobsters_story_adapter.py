"""Tests for lobsters-story adapter."""

from __future__ import annotations

import os

import pytest

from picard.adapters.lobsters_story_adapter import LobstersStoryAdapter
from picard.adapters.base import StoredChunkRef

LIVE = pytest.mark.skipif(
    not os.getenv("LOBSTERS_TOKEN"),
    reason="LOBSTERS_TOKEN not set",
)


def _adapter() -> LobstersStoryAdapter:
    return LobstersStoryAdapter()


@pytest.mark.asyncio
class TestLobstersStoryAdapter:
    async def test_profile(self):
        a = _adapter()
        p = a.profile()
        assert p.name == "lobsters-story"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        a = _adapter()
        chunk = "PCHK:2:manifest1:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "lobsters-story"
        result = await a.read_chunk(ref)
        assert result == chunk

    async def test_delete_chunk(self):
        a = _adapter()
        chunk = "PCHK:2:manifest2:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = _adapter()
        chunk = "PCHK:2:mymanifest:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        refs = await a.list_chunks("mymanifest")
        assert ref in refs

    async def test_health_check(self):
        a = _adapter()
        assert await a.health_check() is True

    async def test_read_missing(self):
        a = _adapter()
        ref = StoredChunkRef(adapter_name="lobsters-story", location='{"id": "nonexistent"}')
        with pytest.raises(KeyError):
            await a.read_chunk(ref)

    @LIVE
    async def test_live_roundtrip(self):
        a = LobstersStoryAdapter()
        chunk = "PCHK:2:live_test:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "lobsters-story"
        result = await a.read_chunk(ref)
        assert result == chunk
