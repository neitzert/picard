import asyncio, os
import pytest
from picard.adapters.twilio_authy_note_adapter import TwilioAuthyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TWILIO_AUTHY_TOKEN"),
    reason="TWILIO_AUTHY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TWILIO_AUTHY_TOKEN"), reason="TWILIO_AUTHY_TOKEN not set")

def test_twilio_authy_note_round_trip():
    async def _run():
        a = TwilioAuthyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "twilio-authy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TWILIO_AUTHY_TOKEN"), reason="TWILIO_AUTHY_TOKEN not set")

def test_twilio_authy_note_health():
    async def _run():
        a = TwilioAuthyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
