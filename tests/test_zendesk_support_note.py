import asyncio, os
import pytest
from picard.adapters.zendesk_support_note_adapter import ZendeskSupportNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZENDESK_SUPPORT_TOKEN"),
    reason="ZENDESK_SUPPORT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ZENDESK_SUPPORT_TOKEN"), reason="ZENDESK_SUPPORT_TOKEN not set")

def test_zendesk_support_note_round_trip():
    async def _run():
        a = ZendeskSupportNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zendesk-support-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ZENDESK_SUPPORT_TOKEN"), reason="ZENDESK_SUPPORT_TOKEN not set")

def test_zendesk_support_note_health():
    async def _run():
        a = ZendeskSupportNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
