import asyncio, os
import pytest
from picard.adapters.diameter_avp_note_adapter import DiameterAvpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DIAMETER_AVP_TOKEN"),
    reason="DIAMETER_AVP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DIAMETER_AVP_TOKEN"), reason="DIAMETER_AVP_TOKEN not set")

def test_diameter_avp_note_round_trip():
    async def _run():
        a = DiameterAvpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "diameter-avp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DIAMETER_AVP_TOKEN"), reason="DIAMETER_AVP_TOKEN not set")

def test_diameter_avp_note_health():
    async def _run():
        a = DiameterAvpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
