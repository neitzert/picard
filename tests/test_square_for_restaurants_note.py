import asyncio, os
import pytest
from picard.adapters.square_for_restaurants_note_adapter import SquareForRestaurantsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SQUARE_FOR_RESTAURANTS_TOKEN"),
    reason="SQUARE_FOR_RESTAURANTS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SQUARE_FOR_RESTAURANTS_TOKEN"), reason="SQUARE_FOR_RESTAURANTS_TOKEN not set")

def test_square_for_restaurants_note_round_trip():
    async def _run():
        a = SquareForRestaurantsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "square-for-restaurants-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SQUARE_FOR_RESTAURANTS_TOKEN"), reason="SQUARE_FOR_RESTAURANTS_TOKEN not set")

def test_square_for_restaurants_note_health():
    async def _run():
        a = SquareForRestaurantsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
