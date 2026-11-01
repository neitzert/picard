import asyncio, os
import pytest
from picard.adapters.cloudflare_durable_note_adapter import CloudflareDurableNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLOUDFLARE_DURABLE_TOKEN"),
    reason="CLOUDFLARE_DURABLE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CLOUDFLARE_DURABLE_TOKEN"), reason="CLOUDFLARE_DURABLE_TOKEN not set")


def test_cloudflare_durable_note_round_trip():
    async def _run():
        a = CloudflareDurableNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cloudflare-durable-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CLOUDFLARE_DURABLE_TOKEN"), reason="CLOUDFLARE_DURABLE_TOKEN not set")


def test_cloudflare_durable_note_health():
    async def _run():
        a = CloudflareDurableNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
