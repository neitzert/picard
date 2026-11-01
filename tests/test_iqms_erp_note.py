import asyncio, os
import pytest
from picard.adapters.iqms_erp_note_adapter import IqmsErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IQMS_ERP_TOKEN"),
    reason="IQMS_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IQMS_ERP_TOKEN"), reason="IQMS_ERP_TOKEN not set")


def test_iqms_erp_note_round_trip():
    async def _run():
        a = IqmsErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "iqms-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IQMS_ERP_TOKEN"), reason="IQMS_ERP_TOKEN not set")


def test_iqms_erp_note_health():
    async def _run():
        a = IqmsErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
