"""Tests for the Discord webhook adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.discord_webhook_adapter import DiscordWebhookAdapter

LIVE = pytest.mark.skipif(not os.getenv("DISCORD_WEBHOOK_URL"), reason="DISCORD_WEBHOOK_URL not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestDiscordWebhookAdapter:
    async def test_profile(self):
        assert DiscordWebhookAdapter().profile().name == "discord-webhook"

    async def test_write_caches(self):
        a = DiscordWebhookAdapter(webhook_url="https://discord.com/api/webhooks/1/tok")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"id": "99", "content": "x"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await DiscordWebhookAdapter().read_chunk(StoredChunkRef(adapter_name="discord-webhook", location='{"message_id":"x"}'))

    async def test_delete(self):
        a = DiscordWebhookAdapter()
        a._cache['{"message_id":"1"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="discord-webhook", location='{"message_id":"1"}')) is True

    async def test_list(self):
        a = DiscordWebhookAdapter()
        a._cache['{"message_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = DiscordWebhookAdapter(webhook_url="https://discord.com/api/webhooks/1/tok")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"id": "1"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = DiscordWebhookAdapter(webhook_url=os.environ["DISCORD_WEBHOOK_URL"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
