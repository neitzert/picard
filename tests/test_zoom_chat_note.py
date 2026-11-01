import asyncio, os
import pytest
from picard.adapters.zoom_chat_note_adapter import ZoomChatNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZOOM_CHAT_TOKEN"),
    reason="ZOOM_CHAT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZOOM_CHAT_TOKEN"), reason="ZOOM_CHAT_TOKEN not set")


def test_zoom_chat_note_round_trip():
    async def _run():
        a = ZoomChatNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zoom-chat-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZOOM_CHAT_TOKEN"), reason="ZOOM_CHAT_TOKEN not set")


def test_zoom_chat_note_health():
    async def _run():
        a = ZoomChatNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
