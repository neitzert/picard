import asyncio, os
import pytest
from picard.adapters.donor_search_note_adapter import DonorSearchNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DONOR_SEARCH_TOKEN"),
    reason="DONOR_SEARCH_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DONOR_SEARCH_TOKEN"), reason="DONOR_SEARCH_TOKEN not set")

def test_donor_search_note_round_trip():
    async def _run():
        a = DonorSearchNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "donor-search-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DONOR_SEARCH_TOKEN"), reason="DONOR_SEARCH_TOKEN not set")

def test_donor_search_note_health():
    async def _run():
        a = DonorSearchNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
