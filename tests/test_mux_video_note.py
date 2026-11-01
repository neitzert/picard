import asyncio, os
import pytest
from picard.adapters.mux_video_note_adapter import MuxVideoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MUX_VIDEO_TOKEN"),
    reason="MUX_VIDEO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MUX_VIDEO_TOKEN"), reason="MUX_VIDEO_TOKEN not set")


def test_mux_video_note_round_trip():
    async def _run():
        a = MuxVideoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mux-video-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MUX_VIDEO_TOKEN"), reason="MUX_VIDEO_TOKEN not set")


def test_mux_video_note_health():
    async def _run():
        a = MuxVideoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
