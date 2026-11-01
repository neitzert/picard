import asyncio, os
import pytest
from picard.adapters.topcon_ag_note_adapter import TopconAgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOPCON_AG_TOKEN"),
    reason="TOPCON_AG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TOPCON_AG_TOKEN"), reason="TOPCON_AG_TOKEN not set")

def test_topcon_ag_note_round_trip():
    async def _run():
        a = TopconAgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "topcon-ag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TOPCON_AG_TOKEN"), reason="TOPCON_AG_TOKEN not set")

def test_topcon_ag_note_health():
    async def _run():
        a = TopconAgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
