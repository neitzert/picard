import asyncio, os
import pytest
from picard.adapters.aiff_name_note_adapter import AiffNameNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AIFF_NAME_NOTE_API_TOKEN"),
    reason="AIFF_NAME_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AIFF_NAME_NOTE_API_TOKEN"), reason="AIFF_NAME_NOTE_API_TOKEN not set")


def test_aiff_name_note_round_trip():
    async def _run():
        a = AiffNameNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aiff-name-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AIFF_NAME_NOTE_API_TOKEN"), reason="AIFF_NAME_NOTE_API_TOKEN not set")


def test_aiff_name_note_health():
    async def _run():
        a = AiffNameNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
