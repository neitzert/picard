"""Tests for the Mattermost post adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.mattermost_post_adapter import MattermostPostAdapter

LIVE = pytest.mark.skipif(not os.getenv("MATTERMOST_ACCESS_TOKEN"), reason="MATTERMOST_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestMattermostPostAdapter:
    async def test_profile(self):
        assert MattermostPostAdapter().profile().name == "mattermost-post"

    async def test_write_caches(self):
        a = MattermostPostAdapter(base_url="http://mm.local", access_token="t", channel_id="ch1")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 201
        resp.json = AsyncMock(return_value={"id": "post99", "message": "x"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = MattermostPostAdapter(base_url="http://mm.local", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"message": "api-msg"})
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="mattermost-post", location='{"post_id":"p1"}'))
        assert result == "api-msg"

    async def test_list(self):
        a = MattermostPostAdapter()
        a._cache['{"post_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = MattermostPostAdapter(base_url="http://mm.local", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"status": "OK"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = MattermostPostAdapter(
            base_url=os.environ.get("MATTERMOST_BASE_URL", ""),
            access_token=os.environ["MATTERMOST_ACCESS_TOKEN"],
            channel_id=os.environ.get("MATTERMOST_CHANNEL_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
