import asyncio, os
import pytest
from picard.adapters.xpo_logistics_note_adapter import XpoLogisticsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("XPO_LOGISTICS_TOKEN"),
    reason="XPO_LOGISTICS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("XPO_LOGISTICS_TOKEN"), reason="XPO_LOGISTICS_TOKEN not set")


def test_xpo_logistics_note_round_trip():
    async def _run():
        a = XpoLogisticsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xpo-logistics-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("XPO_LOGISTICS_TOKEN"), reason="XPO_LOGISTICS_TOKEN not set")


def test_xpo_logistics_note_health():
    async def _run():
        a = XpoLogisticsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
