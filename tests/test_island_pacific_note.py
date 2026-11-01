import asyncio, os
import pytest
from picard.adapters.island_pacific_note_adapter import IslandPacificNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ISLAND_PACIFIC_TOKEN"),
    reason="ISLAND_PACIFIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ISLAND_PACIFIC_TOKEN"), reason="ISLAND_PACIFIC_TOKEN not set")


def test_island_pacific_note_round_trip():
    async def _run():
        a = IslandPacificNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "island-pacific-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ISLAND_PACIFIC_TOKEN"), reason="ISLAND_PACIFIC_TOKEN not set")


def test_island_pacific_note_health():
    async def _run():
        a = IslandPacificNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
