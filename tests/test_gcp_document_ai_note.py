import asyncio, os
import pytest
from picard.adapters.gcp_document_ai_note_adapter import GcpDocumentAiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_DOCUMENT_AI_TOKEN"),
    reason="GCP_DOCUMENT_AI_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_DOCUMENT_AI_TOKEN"), reason="GCP_DOCUMENT_AI_TOKEN not set")

def test_gcp_document_ai_note_round_trip():
    async def _run():
        a = GcpDocumentAiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-document-ai-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_DOCUMENT_AI_TOKEN"), reason="GCP_DOCUMENT_AI_TOKEN not set")

def test_gcp_document_ai_note_health():
    async def _run():
        a = GcpDocumentAiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
