import asyncio, os
import pytest
from picard.adapters.heartland_retail_note_adapter import HeartlandRetailNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HEARTLAND_RETAIL_TOKEN"),
    reason="HEARTLAND_RETAIL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HEARTLAND_RETAIL_TOKEN"), reason="HEARTLAND_RETAIL_TOKEN not set")


def test_heartland_retail_note_round_trip():
    async def _run():
        a = HeartlandRetailNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "heartland-retail-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HEARTLAND_RETAIL_TOKEN"), reason="HEARTLAND_RETAIL_TOKEN not set")


def test_heartland_retail_note_health():
    async def _run():
        a = HeartlandRetailNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
