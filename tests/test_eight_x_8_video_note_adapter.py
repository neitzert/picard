import asyncio, os
import pytest
from picard.adapters.eight_x_8_video_note_adapter import EightX8VideoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EIGHT_X_8_VIDEO_TOKEN"),
    reason="EIGHT_X_8_VIDEO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("EIGHT_X_8_VIDEO_TOKEN"), reason="EIGHT_X_8_VIDEO_TOKEN not set")

def test_eight_x_8_video_note_round_trip():
    async def _run():
        a = EightX8VideoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "eight-x-8-video-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("EIGHT_X_8_VIDEO_TOKEN"), reason="EIGHT_X_8_VIDEO_TOKEN not set")

def test_eight_x_8_video_note_health():
    async def _run():
        a = EightX8VideoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
