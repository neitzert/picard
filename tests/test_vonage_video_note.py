import asyncio, os
import pytest
from picard.adapters.vonage_video_note_adapter import VonageVideoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VONAGE_VIDEO_TOKEN"),
    reason="VONAGE_VIDEO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("VONAGE_VIDEO_TOKEN"), reason="VONAGE_VIDEO_TOKEN not set")

def test_vonage_video_note_round_trip():
    async def _run():
        a = VonageVideoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vonage-video-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("VONAGE_VIDEO_TOKEN"), reason="VONAGE_VIDEO_TOKEN not set")

def test_vonage_video_note_health():
    async def _run():
        a = VonageVideoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
