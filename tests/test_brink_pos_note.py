import asyncio, os
import pytest
from picard.adapters.brink_pos_note_adapter import BrinkPosNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BRINK_POS_TOKEN"),
    reason="BRINK_POS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BRINK_POS_TOKEN"), reason="BRINK_POS_TOKEN not set")


def test_brink_pos_note_round_trip():
    async def _run():
        a = BrinkPosNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "brink-pos-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BRINK_POS_TOKEN"), reason="BRINK_POS_TOKEN not set")


def test_brink_pos_note_health():
    async def _run():
        a = BrinkPosNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
