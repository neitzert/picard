import asyncio, os
import pytest
from picard.adapters.dali_note_adapter import DaliNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DALI_INTERFACE"),
    reason="DALI_INTERFACE not set",
)



@pytest.mark.skipif(not os.getenv("DALI_TOKEN"), reason="DALI_TOKEN not set")


def test_dali_note_round_trip():
    async def _run():
        a = DaliNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dali-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DALI_TOKEN"), reason="DALI_TOKEN not set")


def test_dali_note_health():
    async def _run():
        a = DaliNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
