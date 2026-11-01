import asyncio, os
import pytest
from picard.adapters.channel_advisor_note_adapter import ChannelAdvisorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHANNEL_ADVISOR_TOKEN"),
    reason="CHANNEL_ADVISOR_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CHANNEL_ADVISOR_TOKEN"), reason="CHANNEL_ADVISOR_TOKEN not set")

def test_channel_advisor_note_round_trip():
    async def _run():
        a = ChannelAdvisorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "channel-advisor-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CHANNEL_ADVISOR_TOKEN"), reason="CHANNEL_ADVISOR_TOKEN not set")

def test_channel_advisor_note_health():
    async def _run():
        a = ChannelAdvisorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
