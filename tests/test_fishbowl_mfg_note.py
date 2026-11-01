import asyncio, os
import pytest
from picard.adapters.fishbowl_mfg_note_adapter import FishbowlMfgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FISHBOWL_MFG_TOKEN"),
    reason="FISHBOWL_MFG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FISHBOWL_MFG_TOKEN"), reason="FISHBOWL_MFG_TOKEN not set")


def test_fishbowl_mfg_note_round_trip():
    async def _run():
        a = FishbowlMfgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fishbowl-mfg-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FISHBOWL_MFG_TOKEN"), reason="FISHBOWL_MFG_TOKEN not set")


def test_fishbowl_mfg_note_health():
    async def _run():
        a = FishbowlMfgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
