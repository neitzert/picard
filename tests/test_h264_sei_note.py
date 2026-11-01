import asyncio, os
import pytest
from picard.adapters.h264_sei_note_adapter import H264SeiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("H264_SEI_NOTE_API_TOKEN"),
    reason="H264_SEI_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("H264_SEI_NOTE_API_TOKEN"), reason="H264_SEI_NOTE_API_TOKEN not set")


def test_h264_sei_note_round_trip():
    async def _run():
        a = H264SeiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "h264-sei-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("H264_SEI_NOTE_API_TOKEN"), reason="H264_SEI_NOTE_API_TOKEN not set")


def test_h264_sei_note_health():
    async def _run():
        a = H264SeiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
