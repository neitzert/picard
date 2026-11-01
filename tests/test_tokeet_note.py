import asyncio, os
import pytest
from picard.adapters.tokeet_note_adapter import TokeetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOKEET_TOKEN"),
    reason="TOKEET_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TOKEET_TOKEN"), reason="TOKEET_TOKEN not set")

def test_tokeet_note_round_trip():
    async def _run():
        a = TokeetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tokeet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TOKEET_TOKEN"), reason="TOKEET_TOKEN not set")

def test_tokeet_note_health():
    async def _run():
        a = TokeetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
