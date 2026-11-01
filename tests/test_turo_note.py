import asyncio, os
import pytest
from picard.adapters.turo_note_adapter import TuroNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TURO_TOKEN"),
    reason="TURO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TURO_TOKEN"), reason="TURO_TOKEN not set")


def test_turo_note_round_trip():
    async def _run():
        a = TuroNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "turo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TURO_TOKEN"), reason="TURO_TOKEN not set")


def test_turo_note_health():
    async def _run():
        a = TuroNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
