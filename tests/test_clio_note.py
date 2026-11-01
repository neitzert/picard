import asyncio, os
import pytest
from picard.adapters.clio_note_adapter import ClioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLIO_TOKEN"),
    reason="CLIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CLIO_TOKEN"), reason="CLIO_TOKEN not set")

def test_clio_note_round_trip():
    async def _run():
        a = ClioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "clio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CLIO_TOKEN"), reason="CLIO_TOKEN not set")

def test_clio_note_health():
    async def _run():
        a = ClioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
