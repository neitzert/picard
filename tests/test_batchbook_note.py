import asyncio, os
import pytest
from picard.adapters.batchbook_note_adapter import BatchbookNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BATCHBOOK_TOKEN"),
    reason="BATCHBOOK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BATCHBOOK_TOKEN"), reason="BATCHBOOK_TOKEN not set")

def test_batchbook_note_round_trip():
    async def _run():
        a = BatchbookNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "batchbook-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BATCHBOOK_TOKEN"), reason="BATCHBOOK_TOKEN not set")

def test_batchbook_note_health():
    async def _run():
        a = BatchbookNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
