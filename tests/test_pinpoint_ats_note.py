import asyncio, os
import pytest
from picard.adapters.pinpoint_ats_note_adapter import PinpointAtsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PINPOINT_ATS_TOKEN"),
    reason="PINPOINT_ATS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PINPOINT_ATS_TOKEN"), reason="PINPOINT_ATS_TOKEN not set")

def test_pinpoint_ats_note_round_trip():
    async def _run():
        a = PinpointAtsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pinpoint-ats-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PINPOINT_ATS_TOKEN"), reason="PINPOINT_ATS_TOKEN not set")

def test_pinpoint_ats_note_health():
    async def _run():
        a = PinpointAtsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
