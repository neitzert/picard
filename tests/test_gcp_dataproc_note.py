import asyncio, os
import pytest
from picard.adapters.gcp_dataproc_note_adapter import GcpDataprocNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_DATAPROC_TOKEN"),
    reason="GCP_DATAPROC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_DATAPROC_TOKEN"), reason="GCP_DATAPROC_TOKEN not set")

def test_gcp_dataproc_note_round_trip():
    async def _run():
        a = GcpDataprocNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-dataproc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_DATAPROC_TOKEN"), reason="GCP_DATAPROC_TOKEN not set")

def test_gcp_dataproc_note_health():
    async def _run():
        a = GcpDataprocNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
