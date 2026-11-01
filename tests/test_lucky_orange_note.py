import asyncio, os
import pytest
from picard.adapters.lucky_orange_note_adapter import LuckyOrangeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LUCKY_ORANGE_TOKEN"),
    reason="LUCKY_ORANGE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LUCKY_ORANGE_TOKEN"), reason="LUCKY_ORANGE_TOKEN not set")

def test_lucky_orange_note_round_trip():
    async def _run():
        a = LuckyOrangeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lucky-orange-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LUCKY_ORANGE_TOKEN"), reason="LUCKY_ORANGE_TOKEN not set")

def test_lucky_orange_note_health():
    async def _run():
        a = LuckyOrangeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
