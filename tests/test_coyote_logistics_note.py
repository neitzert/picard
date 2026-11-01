import asyncio, os
import pytest
from picard.adapters.coyote_logistics_note_adapter import CoyoteLogisticsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COYOTE_LOGISTICS_TOKEN"),
    reason="COYOTE_LOGISTICS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COYOTE_LOGISTICS_TOKEN"), reason="COYOTE_LOGISTICS_TOKEN not set")


def test_coyote_logistics_note_round_trip():
    async def _run():
        a = CoyoteLogisticsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "coyote-logistics-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COYOTE_LOGISTICS_TOKEN"), reason="COYOTE_LOGISTICS_TOKEN not set")


def test_coyote_logistics_note_health():
    async def _run():
        a = CoyoteLogisticsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
