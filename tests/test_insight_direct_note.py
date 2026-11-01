import asyncio, os
import pytest
from picard.adapters.insight_direct_note_adapter import InsightDirectNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INSIGHT_DIRECT_TOKEN"),
    reason="INSIGHT_DIRECT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("INSIGHT_DIRECT_TOKEN"), reason="INSIGHT_DIRECT_TOKEN not set")

def test_insight_direct_note_round_trip():
    async def _run():
        a = InsightDirectNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "insight-direct-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("INSIGHT_DIRECT_TOKEN"), reason="INSIGHT_DIRECT_TOKEN not set")

def test_insight_direct_note_health():
    async def _run():
        a = InsightDirectNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
