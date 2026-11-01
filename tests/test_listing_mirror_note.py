import asyncio, os
import pytest
from picard.adapters.listing_mirror_note_adapter import ListingMirrorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LISTING_MIRROR_TOKEN"),
    reason="LISTING_MIRROR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LISTING_MIRROR_TOKEN"), reason="LISTING_MIRROR_TOKEN not set")


def test_listing_mirror_note_round_trip():
    async def _run():
        a = ListingMirrorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "listing-mirror-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LISTING_MIRROR_TOKEN"), reason="LISTING_MIRROR_TOKEN not set")


def test_listing_mirror_note_health():
    async def _run():
        a = ListingMirrorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
