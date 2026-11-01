import asyncio, os
import pytest
from picard.adapters.ieee80211ax_note_adapter import Ieee80211axNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IEEE80211AX_TOKEN"),
    reason="IEEE80211AX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("IEEE80211AX_TOKEN"), reason="IEEE80211AX_TOKEN not set")


def test_ieee80211ax_note_round_trip():
    async def _run():
        a = Ieee80211axNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ieee80211ax-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IEEE80211AX_TOKEN"), reason="IEEE80211AX_TOKEN not set")


def test_ieee80211ax_note_health():
    async def _run():
        a = Ieee80211axNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
