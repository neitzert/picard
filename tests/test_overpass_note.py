import asyncio, os
import pytest
from picard.adapters.overpass_note_adapter import OverpassNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OVERPASS_TOKEN"),
    reason="OVERPASS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OVERPASS_TOKEN"), reason="OVERPASS_TOKEN not set")


def test_overpass_note_round_trip():
    async def _run():
        a = OverpassNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "overpass-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OVERPASS_TOKEN"), reason="OVERPASS_TOKEN not set")


def test_overpass_note_health():
    async def _run():
        a = OverpassNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
