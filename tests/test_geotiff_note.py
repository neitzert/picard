import asyncio, os
import pytest
from picard.adapters.geotiff_note_adapter import GeotiffNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GEOTIFF_TOKEN"),
    reason="GEOTIFF_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GEOTIFF_TOKEN"), reason="GEOTIFF_TOKEN not set")


def test_geotiff_note_round_trip():
    async def _run():
        a = GeotiffNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "geotiff-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GEOTIFF_TOKEN"), reason="GEOTIFF_TOKEN not set")


def test_geotiff_note_health():
    async def _run():
        a = GeotiffNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
