"""Tests for the GameJolt devlog post adapter."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.gamejolt_post_adapter import GamejoltPostAdapter

LIVE = pytest.mark.skipif(not os.getenv("GAMEJOLT_GAME_ID"), reason="GAMEJOLT_GAME_ID not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestGamejoltPostAdapter:
    async def test_profile(self):
        p = GamejoltPostAdapter(game_id="1").profile()
        assert p.name == "gamejolt-post"

    async def test_write_read(self):
        a = GamejoltPostAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = GamejoltPostAdapter()
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="gamejolt-post", location='{"post_id":"x"}'))

    async def test_delete(self):
        a = GamejoltPostAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = GamejoltPostAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health_no_creds(self):
        from unittest.mock import AsyncMock, MagicMock
        a = GamejoltPostAdapter(game_id="1")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 400
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = GamejoltPostAdapter(game_id=os.environ["GAMEJOLT_GAME_ID"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
