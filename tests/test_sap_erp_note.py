import asyncio, os
import pytest
from picard.adapters.sap_erp_note_adapter import SapErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAP_ERP_TOKEN"),
    reason="SAP_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAP_ERP_TOKEN"), reason="SAP_ERP_TOKEN not set")


def test_sap_erp_note_round_trip():
    async def _run():
        a = SapErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sap-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAP_ERP_TOKEN"), reason="SAP_ERP_TOKEN not set")


def test_sap_erp_note_health():
    async def _run():
        a = SapErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
