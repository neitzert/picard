import asyncio, os
import pytest
from picard.adapters.totalchrom_note_adapter import TotalchromNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOTALCHROM_NOTE_API_TOKEN"),
    reason="TOTALCHROM_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TOTALCHROM_NOTE_API_TOKEN"), reason="TOTALCHROM_NOTE_API_TOKEN not set")


def test_totalchrom_note_round_trip():
    async def _run():
        a = TotalchromNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "totalchrom-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TOTALCHROM_NOTE_API_TOKEN"), reason="TOTALCHROM_NOTE_API_TOKEN not set")


def test_totalchrom_note_health():
    async def _run():
        a = TotalchromNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
