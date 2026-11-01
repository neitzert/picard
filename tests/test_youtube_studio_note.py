import asyncio, os
import pytest
from picard.adapters.youtube_studio_note_adapter import YoutubeStudioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("YOUTUBE_STUDIO_TOKEN"),
    reason="YOUTUBE_STUDIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("YOUTUBE_STUDIO_TOKEN"), reason="YOUTUBE_STUDIO_TOKEN not set")

def test_youtube_studio_note_round_trip():
    async def _run():
        a = YoutubeStudioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "youtube-studio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("YOUTUBE_STUDIO_TOKEN"), reason="YOUTUBE_STUDIO_TOKEN not set")

def test_youtube_studio_note_health():
    async def _run():
        a = YoutubeStudioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
