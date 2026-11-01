import asyncio, os
import pytest
from picard.adapters.hubspot_crm_note_adapter import HubspotCrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HUBSPOT_CRM_TOKEN"),
    reason="HUBSPOT_CRM_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HUBSPOT_CRM_TOKEN"), reason="HUBSPOT_CRM_TOKEN not set")

def test_hubspot_crm_note_round_trip():
    async def _run():
        a = HubspotCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hubspot-crm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HUBSPOT_CRM_TOKEN"), reason="HUBSPOT_CRM_TOKEN not set")

def test_hubspot_crm_note_health():
    async def _run():
        a = HubspotCrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
