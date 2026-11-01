import asyncio, os
import pytest
from picard.adapters.podcast_rss_description_adapter import PodcastRssDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PODCAST_RSS_TOKEN"),
    reason="PODCAST_RSS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PODCAST_RSS_TOKEN"), reason="PODCAST_RSS_TOKEN not set")


def test_podcast_rss_description_round_trip():
    async def _run():
        a = PodcastRssDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "podcast-rss-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PODCAST_RSS_TOKEN"), reason="PODCAST_RSS_TOKEN not set")


def test_podcast_rss_description_health():
    async def _run():
        a = PodcastRssDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
