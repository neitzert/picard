import asyncio, os
import pytest
from picard.adapters.xiaomi_store_note_adapter import XiaomiStoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("XIAOMI_STORE_TOKEN"), reason="XIAOMI_STORE_TOKEN not set")

def test_xiaomi_store_note_round_trip():
    async def _run():
        a = XiaomiStoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xiaomi-store-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("XIAOMI_STORE_TOKEN"), reason="XIAOMI_STORE_TOKEN not set")

def test_xiaomi_store_note_health():
    async def _run():
        a = XiaomiStoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
