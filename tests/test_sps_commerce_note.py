import asyncio, os
import pytest
from picard.adapters.sps_commerce_note_adapter import SpsCommerceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPS_COMMERCE_TOKEN"),
    reason="SPS_COMMERCE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SPS_COMMERCE_TOKEN"), reason="SPS_COMMERCE_TOKEN not set")

def test_sps_commerce_note_round_trip():
    async def _run():
        a = SpsCommerceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sps-commerce-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SPS_COMMERCE_TOKEN"), reason="SPS_COMMERCE_TOKEN not set")

def test_sps_commerce_note_health():
    async def _run():
        a = SpsCommerceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
