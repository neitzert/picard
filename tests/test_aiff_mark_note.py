import asyncio, os
import pytest
from picard.adapters.aiff_mark_note_adapter import AiffMarkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AIFF_MARK_NOTE_API_TOKEN"),
    reason="AIFF_MARK_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AIFF_MARK_NOTE_API_TOKEN"), reason="AIFF_MARK_NOTE_API_TOKEN not set")


def test_aiff_mark_note_round_trip():
    async def _run():
        a = AiffMarkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aiff-mark-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AIFF_MARK_NOTE_API_TOKEN"), reason="AIFF_MARK_NOTE_API_TOKEN not set")


def test_aiff_mark_note_health():
    async def _run():
        a = AiffMarkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
