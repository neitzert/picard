import asyncio, os
import pytest
from picard.adapters.comodo_tour_note_adapter import ComodoTourNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COMODO_TOUR_TOKEN"),
    reason="COMODO_TOUR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COMODO_TOUR_TOKEN"), reason="COMODO_TOUR_TOKEN not set")


def test_comodo_tour_note_round_trip():
    async def _run():
        a = ComodoTourNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "comodo-tour-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COMODO_TOUR_TOKEN"), reason="COMODO_TOUR_TOKEN not set")


def test_comodo_tour_note_health():
    async def _run():
        a = ComodoTourNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
