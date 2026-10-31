"""Tests for the Rocket.Chat message adapter."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.rocketchat_message_adapter import RocketChatMessageAdapter

LIVE = pytest.mark.skipif(not os.getenv("ROCKETCHAT_AUTH_TOKEN"), reason="ROCKETCHAT_AUTH_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestRocketChatMessageAdapter:
    async def test_profile(self):
        assert RocketChatMessageAdapter().profile().name == "rocketchat-message"

    async def test_write_caches(self):
        a = RocketChatMessageAdapter(base_url="http://rc.local", auth_token="t", user_id="u1", room_id="gen")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"success": True, "message": {"_id": "mid1", "msg": "x"}})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_cache(self):
        a = RocketChatMessageAdapter(base_url="http://rc.local", auth_token="t", user_id="u1")
        enc = _enc()
        loc = json.dumps({"message_id": "m1"})
        a._cache[loc] = enc
        result = await a.read_chunk(StoredChunkRef(adapter_name="rocketchat-message", location=loc))
        assert result == enc

    async def test_list(self):
        a = RocketChatMessageAdapter()
        loc = json.dumps({"message_id": "1"})
        a._cache[loc] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = RocketChatMessageAdapter(base_url="http://rc.local", auth_token="t", user_id="u1")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = RocketChatMessageAdapter(
            base_url=os.environ.get("ROCKETCHAT_BASE_URL", ""),
            auth_token=os.environ["ROCKETCHAT_AUTH_TOKEN"],
            user_id=os.environ.get("ROCKETCHAT_USER_ID", ""),
            room_id=os.environ.get("ROCKETCHAT_ROOM_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
