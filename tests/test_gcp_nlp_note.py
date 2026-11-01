import asyncio, os
import pytest
from picard.adapters.gcp_nlp_note_adapter import GcpNlpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_NLP_TOKEN"),
    reason="GCP_NLP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_NLP_TOKEN"), reason="GCP_NLP_TOKEN not set")

def test_gcp_nlp_note_round_trip():
    async def _run():
        a = GcpNlpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-nlp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_NLP_TOKEN"), reason="GCP_NLP_TOKEN not set")

def test_gcp_nlp_note_health():
    async def _run():
        a = GcpNlpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
