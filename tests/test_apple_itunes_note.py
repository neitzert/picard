import asyncio, os
import pytest
from picard.adapters.apple_itunes_note_adapter import AppleItunesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("APPLE_ITUNES_TOKEN"),
    reason="APPLE_ITUNES_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("APPLE_ITUNES_TOKEN"), reason="APPLE_ITUNES_TOKEN not set")

def test_apple_itunes_note_round_trip():
    async def _run():
        a = AppleItunesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "apple-itunes-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("APPLE_ITUNES_TOKEN"), reason="APPLE_ITUNES_TOKEN not set")

def test_apple_itunes_note_health():
    async def _run():
        a = AppleItunesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
