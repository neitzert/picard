import asyncio, os
import pytest
from picard.adapters.mov_note_adapter import MovNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MOV_NOTE_API_TOKEN"),
    reason="MOV_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MOV_NOTE_API_TOKEN"), reason="MOV_NOTE_API_TOKEN not set")


def test_mov_note_round_trip():
    async def _run():
        a = MovNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mov-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MOV_NOTE_API_TOKEN"), reason="MOV_NOTE_API_TOKEN not set")


def test_mov_note_health():
    async def _run():
        a = MovNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
