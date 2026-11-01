import asyncio, os
import pytest
from picard.adapters.media_composer_note_adapter import MediaComposerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MEDIA_COMPOSER_TOKEN"),
    reason="MEDIA_COMPOSER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MEDIA_COMPOSER_TOKEN"), reason="MEDIA_COMPOSER_TOKEN not set")

def test_media_composer_note_round_trip():
    async def _run():
        a = MediaComposerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "media-composer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MEDIA_COMPOSER_TOKEN"), reason="MEDIA_COMPOSER_TOKEN not set")

def test_media_composer_note_health():
    async def _run():
        a = MediaComposerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
