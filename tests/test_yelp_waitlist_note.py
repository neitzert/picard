import asyncio, os
import pytest
from picard.adapters.yelp_waitlist_note_adapter import YelpWaitlistNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("YELP_WAITLIST_TOKEN"),
    reason="YELP_WAITLIST_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("YELP_WAITLIST_TOKEN"), reason="YELP_WAITLIST_TOKEN not set")

def test_yelp_waitlist_note_round_trip():
    async def _run():
        a = YelpWaitlistNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "yelp-waitlist-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("YELP_WAITLIST_TOKEN"), reason="YELP_WAITLIST_TOKEN not set")

def test_yelp_waitlist_note_health():
    async def _run():
        a = YelpWaitlistNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
