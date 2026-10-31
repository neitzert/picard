"""Tests for the Epic Games item adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.epicgames_item_adapter import EpicGamesItemAdapter

LIVE = pytest.mark.skipif(not os.getenv("EPICGAMES_TOKEN"), reason="EPICGAMES_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestEpicGamesItemAdapter:
    async def test_profile(self):
        a = EpicGamesItemAdapter()
        p = a.profile()
        assert p.name == "epicgames-item"

    async def test_write_read(self):
        a = EpicGamesItemAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = EpicGamesItemAdapter()
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="epicgames-item", location='{"item_id":"x"}'))

    async def test_delete(self):
        a = EpicGamesItemAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = EpicGamesItemAdapter()
        await a.write_chunk(_enc("tgt"))
        refs = await a.list_chunks("tgt")
        assert len(refs) == 1

    async def test_health(self):
        assert await EpicGamesItemAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = EpicGamesItemAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
