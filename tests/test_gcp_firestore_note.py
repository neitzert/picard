import asyncio, os
import pytest
from picard.adapters.gcp_firestore_note_adapter import GcpFirestoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("GCP_FIRESTORE_TOKEN"), reason="GCP_FIRESTORE_TOKEN not set")

def test_gcp_firestore_note_round_trip():
    async def _run():
        a = GcpFirestoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-firestore-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_FIRESTORE_TOKEN"), reason="GCP_FIRESTORE_TOKEN not set")

def test_gcp_firestore_note_health():
    async def _run():
        a = GcpFirestoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
