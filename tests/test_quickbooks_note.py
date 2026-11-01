import asyncio, os
import pytest
from picard.adapters.quickbooks_note_adapter import QuickbooksNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("QUICKBOOKS_TOKEN"),
    reason="QUICKBOOKS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("QUICKBOOKS_TOKEN"), reason="QUICKBOOKS_TOKEN not set")

def test_quickbooks_note_round_trip():
    async def _run():
        a = QuickbooksNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "quickbooks-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("QUICKBOOKS_TOKEN"), reason="QUICKBOOKS_TOKEN not set")

def test_quickbooks_note_health():
    async def _run():
        a = QuickbooksNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
