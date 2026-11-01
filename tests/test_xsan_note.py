import asyncio, os
import pytest
from picard.adapters.xsan_note_adapter import XsanNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("XSAN_TOKEN"),
    reason="XSAN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("XSAN_TOKEN"), reason="XSAN_TOKEN not set")

def test_xsan_note_round_trip():
    async def _run():
        a = XsanNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xsan-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("XSAN_TOKEN"), reason="XSAN_TOKEN not set")

def test_xsan_note_health():
    async def _run():
        a = XsanNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
