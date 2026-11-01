import asyncio, os
import pytest
from picard.adapters.preqin_note_adapter import PreqinNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PREQIN_TOKEN"),
    reason="PREQIN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PREQIN_TOKEN"), reason="PREQIN_TOKEN not set")

def test_preqin_note_round_trip():
    async def _run():
        a = PreqinNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "preqin-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PREQIN_TOKEN"), reason="PREQIN_TOKEN not set")

def test_preqin_note_health():
    async def _run():
        a = PreqinNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
