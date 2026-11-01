import asyncio, os
import pytest
from picard.adapters.square_appointments_note_adapter import SquareAppointmentsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SQUARE_APPOINTMENTS_TOKEN"),
    reason="SQUARE_APPOINTMENTS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SQUARE_APPOINTMENTS_TOKEN"), reason="SQUARE_APPOINTMENTS_TOKEN not set")


def test_square_appointments_note_round_trip():
    async def _run():
        a = SquareAppointmentsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "square-appointments-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SQUARE_APPOINTMENTS_TOKEN"), reason="SQUARE_APPOINTMENTS_TOKEN not set")


def test_square_appointments_note_health():
    async def _run():
        a = SquareAppointmentsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
