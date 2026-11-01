import asyncio, os
import pytest
from picard.adapters.dwg_note_adapter import DwgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DWG_TOKEN"),
    reason="DWG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DWG_TOKEN"), reason="DWG_TOKEN not set")


def test_dwg_note_round_trip():
    async def _run():
        a = DwgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dwg-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DWG_TOKEN"), reason="DWG_TOKEN not set")


def test_dwg_note_health():
    async def _run():
        a = DwgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
