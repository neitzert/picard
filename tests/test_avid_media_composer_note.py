import asyncio, os
import pytest
from picard.adapters.avid_media_composer_note_adapter import AvidMediaComposerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AVID_MEDIA_COMPOSER_TOKEN"),
    reason="AVID_MEDIA_COMPOSER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AVID_MEDIA_COMPOSER_TOKEN"), reason="AVID_MEDIA_COMPOSER_TOKEN not set")


def test_avid_media_composer_note_round_trip():
    async def _run():
        a = AvidMediaComposerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "avid-media-composer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AVID_MEDIA_COMPOSER_TOKEN"), reason="AVID_MEDIA_COMPOSER_TOKEN not set")


def test_avid_media_composer_note_health():
    async def _run():
        a = AvidMediaComposerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
