import asyncio, os
import pytest
from picard.adapters.wordpress_post_note_adapter import WordpressPostNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WORDPRESS_POST_TOKEN"),
    reason="WORDPRESS_POST_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WORDPRESS_POST_TOKEN"), reason="WORDPRESS_POST_TOKEN not set")

def test_wordpress_post_note_round_trip():
    async def _run():
        a = WordpressPostNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wordpress-post-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WORDPRESS_POST_TOKEN"), reason="WORDPRESS_POST_TOKEN not set")

def test_wordpress_post_note_health():
    async def _run():
        a = WordpressPostNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
