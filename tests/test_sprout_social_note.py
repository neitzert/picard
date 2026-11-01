import asyncio, os
import pytest
from picard.adapters.sprout_social_note_adapter import SproutSocialNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPROUT_SOCIAL_TOKEN"),
    reason="SPROUT_SOCIAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SPROUT_SOCIAL_TOKEN"), reason="SPROUT_SOCIAL_TOKEN not set")


def test_sprout_social_note_round_trip():
    async def _run():
        a = SproutSocialNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sprout-social-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SPROUT_SOCIAL_TOKEN"), reason="SPROUT_SOCIAL_TOKEN not set")


def test_sprout_social_note_health():
    async def _run():
        a = SproutSocialNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
