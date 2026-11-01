import asyncio, os
import pytest
from picard.adapters.ieee8021ad_note_adapter import Ieee8021adNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IEEE8021AD_TOKEN"),
    reason="IEEE8021AD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IEEE8021AD_TOKEN"), reason="IEEE8021AD_TOKEN not set")


def test_ieee8021ad_note_round_trip():
    async def _run():
        a = Ieee8021adNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ieee8021ad-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IEEE8021AD_TOKEN"), reason="IEEE8021AD_TOKEN not set")


def test_ieee8021ad_note_health():
    async def _run():
        a = Ieee8021adNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
