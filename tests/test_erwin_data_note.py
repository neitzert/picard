import asyncio, os
import pytest
from picard.adapters.erwin_data_note_adapter import ErwinDataNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ERWIN_DATA_TOKEN"),
    reason="ERWIN_DATA_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ERWIN_DATA_TOKEN"), reason="ERWIN_DATA_TOKEN not set")

def test_erwin_data_note_round_trip():
    async def _run():
        a = ErwinDataNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "erwin-data-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ERWIN_DATA_TOKEN"), reason="ERWIN_DATA_TOKEN not set")

def test_erwin_data_note_health():
    async def _run():
        a = ErwinDataNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
