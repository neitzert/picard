import asyncio, os
import pytest
from picard.adapters.helpscout_support_note_adapter import HelpscoutSupportNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HELPSCOUT_SUPPORT_TOKEN"),
    reason="HELPSCOUT_SUPPORT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HELPSCOUT_SUPPORT_TOKEN"), reason="HELPSCOUT_SUPPORT_TOKEN not set")

def test_helpscout_support_note_round_trip():
    async def _run():
        a = HelpscoutSupportNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "helpscout-support-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HELPSCOUT_SUPPORT_TOKEN"), reason="HELPSCOUT_SUPPORT_TOKEN not set")

def test_helpscout_support_note_health():
    async def _run():
        a = HelpscoutSupportNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
