import asyncio, os
import pytest
from picard.adapters.carto_note_adapter import CartoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CARTO_TOKEN"),
    reason="CARTO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CARTO_TOKEN"), reason="CARTO_TOKEN not set")


def test_carto_note_round_trip():
    async def _run():
        a = CartoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "carto-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CARTO_TOKEN"), reason="CARTO_TOKEN not set")


def test_carto_note_health():
    async def _run():
        a = CartoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
