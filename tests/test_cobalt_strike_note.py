import asyncio, os
import pytest
from picard.adapters.cobalt_strike_note_adapter import CobaltStrikeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COBALT_STRIKE_TOKEN"),
    reason="COBALT_STRIKE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("COBALT_STRIKE_TOKEN"), reason="COBALT_STRIKE_TOKEN not set")

def test_cobalt_strike_note_round_trip():
    async def _run():
        a = CobaltStrikeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cobalt-strike-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("COBALT_STRIKE_TOKEN"), reason="COBALT_STRIKE_TOKEN not set")

def test_cobalt_strike_note_health():
    async def _run():
        a = CobaltStrikeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
