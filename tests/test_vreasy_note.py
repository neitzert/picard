import asyncio, os
import pytest
from picard.adapters.vreasy_note_adapter import VreasyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VREASY_TOKEN"),
    reason="VREASY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("VREASY_TOKEN"), reason="VREASY_TOKEN not set")

def test_vreasy_note_round_trip():
    async def _run():
        a = VreasyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vreasy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("VREASY_TOKEN"), reason="VREASY_TOKEN not set")

def test_vreasy_note_health():
    async def _run():
        a = VreasyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
