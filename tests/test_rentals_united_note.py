import asyncio, os
import pytest
from picard.adapters.rentals_united_note_adapter import RentalsUnitedNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RENTALS_UNITED_TOKEN"),
    reason="RENTALS_UNITED_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RENTALS_UNITED_TOKEN"), reason="RENTALS_UNITED_TOKEN not set")

def test_rentals_united_note_round_trip():
    async def _run():
        a = RentalsUnitedNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rentals-united-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RENTALS_UNITED_TOKEN"), reason="RENTALS_UNITED_TOKEN not set")

def test_rentals_united_note_health():
    async def _run():
        a = RentalsUnitedNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
