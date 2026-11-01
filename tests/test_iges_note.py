import asyncio, os
import pytest
from picard.adapters.iges_note_adapter import IgesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IGES_TOKEN"),
    reason="IGES_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IGES_TOKEN"), reason="IGES_TOKEN not set")


def test_iges_note_round_trip():
    async def _run():
        a = IgesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "iges-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IGES_TOKEN"), reason="IGES_TOKEN not set")


def test_iges_note_health():
    async def _run():
        a = IgesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
