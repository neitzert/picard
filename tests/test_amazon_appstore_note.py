import asyncio, os
import pytest
from picard.adapters.amazon_appstore_note_adapter import AmazonAppstoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("AMAZON_APPSTORE_TOKEN"), reason="AMAZON_APPSTORE_TOKEN not set")

def test_amazon_appstore_note_round_trip():
    async def _run():
        a = AmazonAppstoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "amazon-appstore-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AMAZON_APPSTORE_TOKEN"), reason="AMAZON_APPSTORE_TOKEN not set")

def test_amazon_appstore_note_health():
    async def _run():
        a = AmazonAppstoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
