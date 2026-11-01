import asyncio, os
import pytest
from picard.adapters.api_video_note_adapter import ApiVideoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("API_VIDEO_TOKEN"),
    reason="API_VIDEO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("API_VIDEO_TOKEN"), reason="API_VIDEO_TOKEN not set")


def test_api_video_note_round_trip():
    async def _run():
        a = ApiVideoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "api-video-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("API_VIDEO_TOKEN"), reason="API_VIDEO_TOKEN not set")


def test_api_video_note_health():
    async def _run():
        a = ApiVideoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
