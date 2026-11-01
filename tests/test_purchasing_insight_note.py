import asyncio, os
import pytest
from picard.adapters.purchasing_insight_note_adapter import PurchasingInsightNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PURCHASING_INSIGHT_TOKEN"),
    reason="PURCHASING_INSIGHT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PURCHASING_INSIGHT_TOKEN"), reason="PURCHASING_INSIGHT_TOKEN not set")


def test_purchasing_insight_note_round_trip():
    async def _run():
        a = PurchasingInsightNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "purchasing-insight-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PURCHASING_INSIGHT_TOKEN"), reason="PURCHASING_INSIGHT_TOKEN not set")


def test_purchasing_insight_note_health():
    async def _run():
        a = PurchasingInsightNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
