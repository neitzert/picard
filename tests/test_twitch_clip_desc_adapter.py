"""Tests for the Twitch clip description adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.twitch_clip_desc_adapter import TwitchClipDescAdapter

LIVE = pytest.mark.skipif(not os.getenv("TWITCH_ACCESS_TOKEN"), reason="TWITCH_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def _mock_resp(status=200, json_data=None):
    resp = AsyncMock()
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    resp.status = status
    resp.json = AsyncMock(return_value=json_data or {})
    return resp


@pytest.mark.asyncio
class TestTwitchClipDescAdapter:
    async def test_profile(self):
        p = TwitchClipDescAdapter(client_id="c", access_token="t").profile()
        assert p.name == "twitch-clip-desc"
        assert p.max_chunk_bytes == 100

    async def test_write_caches(self):
        a = TwitchClipDescAdapter(client_id="c", access_token="t")
        session = AsyncMock()
        session.patch = MagicMock(return_value=_mock_resp())
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = TwitchClipDescAdapter()
        resp = _mock_resp(status=200, json_data={"data": []})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="twitch-clip-desc", location='{"clip_id":"x"}'))

    async def test_delete(self):
        a = TwitchClipDescAdapter()
        import json, uuid
        loc = json.dumps({"clip_id": uuid.uuid4().hex[:12]})
        a._cache[loc] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="twitch-clip-desc", location=loc)) is True

    async def test_list(self):
        a = TwitchClipDescAdapter()
        a._cache['{"clip_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = TwitchClipDescAdapter(client_id="c", access_token="t")
        resp = _mock_resp(status=401)
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = TwitchClipDescAdapter(
            client_id=os.environ.get("TWITCH_CLIENT_ID", ""),
            access_token=os.environ["TWITCH_ACCESS_TOKEN"],
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
