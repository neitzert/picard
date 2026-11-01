import asyncio, os
import pytest
from picard.adapters.blue_yonder_note_adapter import BlueYonderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BLUE_YONDER_TOKEN"),
    reason="BLUE_YONDER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BLUE_YONDER_TOKEN"), reason="BLUE_YONDER_TOKEN not set")


def test_blue_yonder_note_round_trip():
    async def _run():
        a = BlueYonderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "blue-yonder-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BLUE_YONDER_TOKEN"), reason="BLUE_YONDER_TOKEN not set")


def test_blue_yonder_note_health():
    async def _run():
        a = BlueYonderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
