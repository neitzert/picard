import asyncio, os
import pytest
from picard.adapters.pure_chat_note_adapter import PureChatNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PURE_CHAT_TOKEN"),
    reason="PURE_CHAT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PURE_CHAT_TOKEN"), reason="PURE_CHAT_TOKEN not set")


def test_pure_chat_note_round_trip():
    async def _run():
        a = PureChatNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pure-chat-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PURE_CHAT_TOKEN"), reason="PURE_CHAT_TOKEN not set")


def test_pure_chat_note_health():
    async def _run():
        a = PureChatNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
