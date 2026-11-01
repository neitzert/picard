import asyncio, os
import pytest
from picard.adapters.level_music_note_adapter import LevelMusicNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LEVEL_MUSIC_TOKEN"),
    reason="LEVEL_MUSIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LEVEL_MUSIC_TOKEN"), reason="LEVEL_MUSIC_TOKEN not set")


def test_level_music_note_round_trip():
    async def _run():
        a = LevelMusicNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "level-music-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LEVEL_MUSIC_TOKEN"), reason="LEVEL_MUSIC_TOKEN not set")


def test_level_music_note_health():
    async def _run():
        a = LevelMusicNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
