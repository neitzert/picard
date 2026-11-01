import asyncio, os
import pytest
from picard.adapters.gcp_spanner_note_adapter import GcpSpannerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_SPANNER_TOKEN"),
    reason="GCP_SPANNER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_SPANNER_TOKEN"), reason="GCP_SPANNER_TOKEN not set")

def test_gcp_spanner_note_round_trip():
    async def _run():
        a = GcpSpannerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-spanner-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_SPANNER_TOKEN"), reason="GCP_SPANNER_TOKEN not set")

def test_gcp_spanner_note_health():
    async def _run():
        a = GcpSpannerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
