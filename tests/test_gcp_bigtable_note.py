import asyncio, os
import pytest
from picard.adapters.gcp_bigtable_note_adapter import GcpBigtableNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_BIGTABLE_TOKEN"),
    reason="GCP_BIGTABLE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_BIGTABLE_TOKEN"), reason="GCP_BIGTABLE_TOKEN not set")

def test_gcp_bigtable_note_round_trip():
    async def _run():
        a = GcpBigtableNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-bigtable-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_BIGTABLE_TOKEN"), reason="GCP_BIGTABLE_TOKEN not set")

def test_gcp_bigtable_note_health():
    async def _run():
        a = GcpBigtableNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
