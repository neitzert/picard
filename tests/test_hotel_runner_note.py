import asyncio, os
import pytest
from picard.adapters.hotel_runner_note_adapter import HotelRunnerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HOTEL_RUNNER_TOKEN"),
    reason="HOTEL_RUNNER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HOTEL_RUNNER_TOKEN"), reason="HOTEL_RUNNER_TOKEN not set")

def test_hotel_runner_note_round_trip():
    async def _run():
        a = HotelRunnerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hotel-runner-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HOTEL_RUNNER_TOKEN"), reason="HOTEL_RUNNER_TOKEN not set")

def test_hotel_runner_note_health():
    async def _run():
        a = HotelRunnerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
