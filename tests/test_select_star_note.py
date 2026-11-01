import asyncio, os
import pytest
from picard.adapters.select_star_note_adapter import SelectStarNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SELECT_STAR_TOKEN"),
    reason="SELECT_STAR_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SELECT_STAR_TOKEN"), reason="SELECT_STAR_TOKEN not set")

def test_select_star_note_round_trip():
    async def _run():
        a = SelectStarNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "select-star-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SELECT_STAR_TOKEN"), reason="SELECT_STAR_TOKEN not set")

def test_select_star_note_health():
    async def _run():
        a = SelectStarNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
