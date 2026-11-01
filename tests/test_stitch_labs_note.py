import asyncio, os
import pytest
from picard.adapters.stitch_labs_note_adapter import StitchLabsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STITCH_LABS_TOKEN"),
    reason="STITCH_LABS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("STITCH_LABS_TOKEN"), reason="STITCH_LABS_TOKEN not set")


def test_stitch_labs_note_round_trip():
    async def _run():
        a = StitchLabsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "stitch-labs-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("STITCH_LABS_TOKEN"), reason="STITCH_LABS_TOKEN not set")


def test_stitch_labs_note_health():
    async def _run():
        a = StitchLabsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
