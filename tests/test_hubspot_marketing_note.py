import asyncio, os
import pytest
from picard.adapters.hubspot_marketing_note_adapter import HubspotMarketingNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HUBSPOT_MARKETING_TOKEN"),
    reason="HUBSPOT_MARKETING_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HUBSPOT_MARKETING_TOKEN"), reason="HUBSPOT_MARKETING_TOKEN not set")

def test_hubspot_marketing_note_round_trip():
    async def _run():
        a = HubspotMarketingNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hubspot-marketing-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HUBSPOT_MARKETING_TOKEN"), reason="HUBSPOT_MARKETING_TOKEN not set")

def test_hubspot_marketing_note_health():
    async def _run():
        a = HubspotMarketingNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
