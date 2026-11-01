import asyncio, os
import pytest
from picard.adapters.cloudflare_stream_note_adapter import CloudflareStreamNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLOUDFLARE_STREAM_TOKEN"),
    reason="CLOUDFLARE_STREAM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CLOUDFLARE_STREAM_TOKEN"), reason="CLOUDFLARE_STREAM_TOKEN not set")


def test_cloudflare_stream_note_round_trip():
    async def _run():
        a = CloudflareStreamNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cloudflare-stream-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CLOUDFLARE_STREAM_TOKEN"), reason="CLOUDFLARE_STREAM_TOKEN not set")


def test_cloudflare_stream_note_health():
    async def _run():
        a = CloudflareStreamNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
