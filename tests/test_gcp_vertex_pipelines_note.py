import asyncio, os
import pytest
from picard.adapters.gcp_vertex_pipelines_note_adapter import GcpVertexPipelinesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_VERTEX_PIPELINES_TOKEN"),
    reason="GCP_VERTEX_PIPELINES_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_VERTEX_PIPELINES_TOKEN"), reason="GCP_VERTEX_PIPELINES_TOKEN not set")

def test_gcp_vertex_pipelines_note_round_trip():
    async def _run():
        a = GcpVertexPipelinesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-vertex-pipelines-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_VERTEX_PIPELINES_TOKEN"), reason="GCP_VERTEX_PIPELINES_TOKEN not set")

def test_gcp_vertex_pipelines_note_health():
    async def _run():
        a = GcpVertexPipelinesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
