import asyncio, os
import pytest
from picard.adapters.cvent_note_adapter import CventNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CVENT_TOKEN"),
    reason="CVENT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CVENT_TOKEN"), reason="CVENT_TOKEN not set")

def test_cvent_note_round_trip():
    async def _run():
        a = CventNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cvent-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CVENT_TOKEN"), reason="CVENT_TOKEN not set")

def test_cvent_note_health():
    async def _run():
        a = CventNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
