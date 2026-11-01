import asyncio, os
import pytest
from picard.adapters.bgp_largecommunity_note_adapter import BgpLargecommunityNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BGP_NEIGHBOR"),
    reason="BGP_NEIGHBOR not set",
)



@pytest.mark.skipif(not os.getenv("BGP_LARGECOMMUNITY_NOTE_TOKEN"), reason="BGP_LARGECOMMUNITY_NOTE_TOKEN not set")


def test_bgp_largecommunity_note_round_trip():
    async def _run():
        a = BgpLargecommunityNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bgp-largecommunity-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BGP_LARGECOMMUNITY_NOTE_TOKEN"), reason="BGP_LARGECOMMUNITY_NOTE_TOKEN not set")


def test_bgp_largecommunity_note_health():
    async def _run():
        a = BgpLargecommunityNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
