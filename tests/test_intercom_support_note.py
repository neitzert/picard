import asyncio, os
import pytest
from picard.adapters.intercom_support_note_adapter import IntercomSupportNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INTERCOM_SUPPORT_TOKEN"),
    reason="INTERCOM_SUPPORT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("INTERCOM_SUPPORT_TOKEN"), reason="INTERCOM_SUPPORT_TOKEN not set")

def test_intercom_support_note_round_trip():
    async def _run():
        a = IntercomSupportNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "intercom-support-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("INTERCOM_SUPPORT_TOKEN"), reason="INTERCOM_SUPPORT_TOKEN not set")

def test_intercom_support_note_health():
    async def _run():
        a = IntercomSupportNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
