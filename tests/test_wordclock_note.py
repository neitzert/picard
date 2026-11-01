import asyncio, os
import pytest
from picard.adapters.wordclock_note_adapter import WordclockNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WORDCLOCK_TOKEN"),
    reason="WORDCLOCK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WORDCLOCK_TOKEN"), reason="WORDCLOCK_TOKEN not set")


def test_wordclock_note_round_trip():
    async def _run():
        a = WordclockNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wordclock-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WORDCLOCK_TOKEN"), reason="WORDCLOCK_TOKEN not set")


def test_wordclock_note_health():
    async def _run():
        a = WordclockNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
