import asyncio, os
import pytest
from picard.adapters.cloudflare_pages_note_adapter import CloudflarePagesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLOUDFLARE_PAGES_TOKEN"),
    reason="CLOUDFLARE_PAGES_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CLOUDFLARE_PAGES_TOKEN"), reason="CLOUDFLARE_PAGES_TOKEN not set")


def test_cloudflare_pages_note_round_trip():
    async def _run():
        a = CloudflarePagesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cloudflare-pages-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CLOUDFLARE_PAGES_TOKEN"), reason="CLOUDFLARE_PAGES_TOKEN not set")


def test_cloudflare_pages_note_health():
    async def _run():
        a = CloudflarePagesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
