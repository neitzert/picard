import asyncio, os
import pytest
from picard.adapters.stitch_data_note_adapter import StitchDataNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STITCH_DATA_TOKEN"),
    reason="STITCH_DATA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("STITCH_DATA_TOKEN"), reason="STITCH_DATA_TOKEN not set")


def test_stitch_data_note_round_trip():
    async def _run():
        a = StitchDataNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "stitch-data-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("STITCH_DATA_TOKEN"), reason="STITCH_DATA_TOKEN not set")


def test_stitch_data_note_health():
    async def _run():
        a = StitchDataNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
