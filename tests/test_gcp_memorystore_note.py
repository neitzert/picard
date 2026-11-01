import asyncio, os
import pytest
from picard.adapters.gcp_memorystore_note_adapter import GcpMemorystoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("GCP_MEMORYSTORE_TOKEN"), reason="GCP_MEMORYSTORE_TOKEN not set")

def test_gcp_memorystore_note_round_trip():
    async def _run():
        a = GcpMemorystoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-memorystore-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_MEMORYSTORE_TOKEN"), reason="GCP_MEMORYSTORE_TOKEN not set")

def test_gcp_memorystore_note_health():
    async def _run():
        a = GcpMemorystoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
