import asyncio, os
import pytest
from picard.adapters.real_geeks_note_adapter import RealGeeksNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REAL_GEEKS_TOKEN"),
    reason="REAL_GEEKS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("REAL_GEEKS_TOKEN"), reason="REAL_GEEKS_TOKEN not set")

def test_real_geeks_note_round_trip():
    async def _run():
        a = RealGeeksNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "real-geeks-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("REAL_GEEKS_TOKEN"), reason="REAL_GEEKS_TOKEN not set")

def test_real_geeks_note_health():
    async def _run():
        a = RealGeeksNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
