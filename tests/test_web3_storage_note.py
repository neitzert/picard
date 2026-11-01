import asyncio, os
import pytest
from picard.adapters.web3_storage_note_adapter import Web3StorageNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)



@pytest.mark.skipif(not os.getenv("WEB3_STORAGE_TOKEN"), reason="WEB3_STORAGE_TOKEN not set")


def test_web3_storage_note_round_trip():
    async def _run():
        a = Web3StorageNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "web3-storage-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WEB3_STORAGE_TOKEN"), reason="WEB3_STORAGE_TOKEN not set")


def test_web3_storage_note_health():
    async def _run():
        a = Web3StorageNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
