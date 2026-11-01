import asyncio, os
import pytest
from picard.adapters.navan_note_adapter import NavanNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NAVAN_TOKEN"),
    reason="NAVAN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NAVAN_TOKEN"), reason="NAVAN_TOKEN not set")

def test_navan_note_round_trip():
    async def _run():
        a = NavanNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "navan-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NAVAN_TOKEN"), reason="NAVAN_TOKEN not set")

def test_navan_note_health():
    async def _run():
        a = NavanNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
