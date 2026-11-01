import asyncio, os
import pytest
from picard.adapters.wyzant_note_adapter import WyzantNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WYZANT_TOKEN"),
    reason="WYZANT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WYZANT_TOKEN"), reason="WYZANT_TOKEN not set")

def test_wyzant_note_round_trip():
    async def _run():
        a = WyzantNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wyzant-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WYZANT_TOKEN"), reason="WYZANT_TOKEN not set")

def test_wyzant_note_health():
    async def _run():
        a = WyzantNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
