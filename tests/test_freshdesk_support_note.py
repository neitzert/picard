import asyncio, os
import pytest
from picard.adapters.freshdesk_support_note_adapter import FreshdeskSupportNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FRESHDESK_SUPPORT_TOKEN"),
    reason="FRESHDESK_SUPPORT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FRESHDESK_SUPPORT_TOKEN"), reason="FRESHDESK_SUPPORT_TOKEN not set")

def test_freshdesk_support_note_round_trip():
    async def _run():
        a = FreshdeskSupportNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "freshdesk-support-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FRESHDESK_SUPPORT_TOKEN"), reason="FRESHDESK_SUPPORT_TOKEN not set")

def test_freshdesk_support_note_health():
    async def _run():
        a = FreshdeskSupportNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
