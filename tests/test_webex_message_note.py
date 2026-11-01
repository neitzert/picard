import asyncio, os
import pytest
from picard.adapters.webex_message_note_adapter import WebexMessageNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WEBEX_MESSAGE_TOKEN"),
    reason="WEBEX_MESSAGE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WEBEX_MESSAGE_TOKEN"), reason="WEBEX_MESSAGE_TOKEN not set")


def test_webex_message_note_round_trip():
    async def _run():
        a = WebexMessageNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "webex-message-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WEBEX_MESSAGE_TOKEN"), reason="WEBEX_MESSAGE_TOKEN not set")


def test_webex_message_note_health():
    async def _run():
        a = WebexMessageNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
