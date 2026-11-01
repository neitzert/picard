import asyncio, os
import pytest
from picard.adapters.ringcentral_video_note_adapter import RingcentralVideoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RINGCENTRAL_VIDEO_TOKEN"),
    reason="RINGCENTRAL_VIDEO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RINGCENTRAL_VIDEO_TOKEN"), reason="RINGCENTRAL_VIDEO_TOKEN not set")

def test_ringcentral_video_note_round_trip():
    async def _run():
        a = RingcentralVideoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ringcentral-video-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RINGCENTRAL_VIDEO_TOKEN"), reason="RINGCENTRAL_VIDEO_TOKEN not set")

def test_ringcentral_video_note_health():
    async def _run():
        a = RingcentralVideoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
