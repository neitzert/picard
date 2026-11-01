import asyncio, os
import pytest
from picard.adapters.active_campaign_note_adapter import ActiveCampaignNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ACTIVE_CAMPAIGN_TOKEN"),
    reason="ACTIVE_CAMPAIGN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ACTIVE_CAMPAIGN_TOKEN"), reason="ACTIVE_CAMPAIGN_TOKEN not set")


def test_active_campaign_note_round_trip():
    async def _run():
        a = ActiveCampaignNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "active-campaign-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ACTIVE_CAMPAIGN_TOKEN"), reason="ACTIVE_CAMPAIGN_TOKEN not set")


def test_active_campaign_note_health():
    async def _run():
        a = ActiveCampaignNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
