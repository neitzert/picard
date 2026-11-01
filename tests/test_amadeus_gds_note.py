import asyncio, os
import pytest
from picard.adapters.amadeus_gds_note_adapter import AmadeusGdsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AMADEUS_GDS_TOKEN"),
    reason="AMADEUS_GDS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AMADEUS_GDS_TOKEN"), reason="AMADEUS_GDS_TOKEN not set")


def test_amadeus_gds_note_round_trip():
    async def _run():
        a = AmadeusGdsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "amadeus-gds-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AMADEUS_GDS_TOKEN"), reason="AMADEUS_GDS_TOKEN not set")


def test_amadeus_gds_note_health():
    async def _run():
        a = AmadeusGdsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
