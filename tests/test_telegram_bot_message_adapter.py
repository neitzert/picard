"""Tests for the Telegram bot message adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.telegram_bot_message_adapter import TelegramBotMessageAdapter

LIVE = pytest.mark.skipif(not os.getenv("TELEGRAM_BOT_TOKEN"), reason="TELEGRAM_BOT_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestTelegramBotMessageAdapter:
    async def test_profile(self):
        assert TelegramBotMessageAdapter().profile().name == "telegram-bot-message"

    async def test_write_caches(self):
        a = TelegramBotMessageAdapter(bot_token="t", chat_id="c")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"ok": True, "result": {"message_id": 42}})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await TelegramBotMessageAdapter().read_chunk(StoredChunkRef(adapter_name="telegram-bot-message", location='{"message_id":"x"}'))

    async def test_delete(self):
        a = TelegramBotMessageAdapter()
        a._cache['{"message_id":"1"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="telegram-bot-message", location='{"message_id":"1"}')) is True

    async def test_list(self):
        a = TelegramBotMessageAdapter()
        a._cache['{"message_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = TelegramBotMessageAdapter(bot_token="t")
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
        a = TelegramBotMessageAdapter(
            bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
            chat_id=os.environ.get("TELEGRAM_CHAT_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
