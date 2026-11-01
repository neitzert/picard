import asyncio, os
import pytest
from picard.adapters.m1_erp_note_adapter import M1ErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("M1_ERP_TOKEN"),
    reason="M1_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("M1_ERP_TOKEN"), reason="M1_ERP_TOKEN not set")


def test_m1_erp_note_round_trip():
    async def _run():
        a = M1ErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "m1-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("M1_ERP_TOKEN"), reason="M1_ERP_TOKEN not set")


def test_m1_erp_note_health():
    async def _run():
        a = M1ErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
