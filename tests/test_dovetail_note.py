import asyncio, os
import pytest
from picard.adapters.dovetail_note_adapter import DovetailNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DOVETAIL_TOKEN"),
    reason="DOVETAIL_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DOVETAIL_TOKEN"), reason="DOVETAIL_TOKEN not set")

def test_dovetail_note_round_trip():
    async def _run():
        a = DovetailNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dovetail-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DOVETAIL_TOKEN"), reason="DOVETAIL_TOKEN not set")

def test_dovetail_note_health():
    async def _run():
        a = DovetailNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
