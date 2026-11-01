import asyncio, os
import pytest, pytest
from picard.adapters.sap_crm_note_adapter import SapCrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAP_CRM_TOKEN"),
    reason="SAP_CRM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAP_CRM_TOKEN"), reason="SAP_CRM_TOKEN not set")


def test_sap_crm_note_round_trip():
    async def _run():
        a = SapCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sap-crm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAP_CRM_TOKEN"), reason="SAP_CRM_TOKEN not set")


def test_sap_crm_note_health():
    async def _run():
        a = SapCrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAP_CRM_TOKEN"), reason="SAP_CRM_TOKEN not set")


def test_sap_crm_note_list():
    async def _run():
        a = SapCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "sap-crm-note" for r in chunks)
    asyncio.run(_run())
