"""Tests for the Slack message adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.slack_message_adapter import SlackMessageAdapter

LIVE = pytest.mark.skipif(not os.getenv("SLACK_BOT_TOKEN"), reason="SLACK_BOT_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSlackMessageAdapter:
    async def test_profile(self):
        assert SlackMessageAdapter().profile().name == "slack-message"

    async def test_write_caches(self):
        a = SlackMessageAdapter(bot_token="xoxb-t", channel="C1")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"ok": True, "ts": "12345.000"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await SlackMessageAdapter().read_chunk(StoredChunkRef(adapter_name="slack-message", location='{"ts":"x"}'))

    async def test_delete(self):
        a = SlackMessageAdapter()
        a._cache['{"ts":"1"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="slack-message", location='{"ts":"1"}')) is True

    async def test_list(self):
        a = SlackMessageAdapter()
        a._cache['{"ts":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = SlackMessageAdapter(bot_token="xoxb-t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"ok": True})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = SlackMessageAdapter(
            bot_token=os.environ["SLACK_BOT_TOKEN"],
            channel=os.environ.get("SLACK_CHANNEL", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
