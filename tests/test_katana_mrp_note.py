import asyncio, os
import pytest
from picard.adapters.katana_mrp_note_adapter import KatanaMrpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KATANA_MRP_TOKEN"),
    reason="KATANA_MRP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KATANA_MRP_TOKEN"), reason="KATANA_MRP_TOKEN not set")


def test_katana_mrp_note_round_trip():
    async def _run():
        a = KatanaMrpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "katana-mrp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KATANA_MRP_TOKEN"), reason="KATANA_MRP_TOKEN not set")


def test_katana_mrp_note_health():
    async def _run():
        a = KatanaMrpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
