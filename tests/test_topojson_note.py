import asyncio, os
import pytest
from picard.adapters.topojson_note_adapter import TopojsonNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOPOJSON_TOKEN"),
    reason="TOPOJSON_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TOPOJSON_TOKEN"), reason="TOPOJSON_TOKEN not set")


def test_topojson_note_round_trip():
    async def _run():
        a = TopojsonNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "topojson-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TOPOJSON_TOKEN"), reason="TOPOJSON_TOKEN not set")


def test_topojson_note_health():
    async def _run():
        a = TopojsonNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
