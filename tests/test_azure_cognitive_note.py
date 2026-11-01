import asyncio, os
import pytest
from picard.adapters.azure_cognitive_note_adapter import AzureCognitiveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_COGNITIVE_TOKEN"),
    reason="AZURE_COGNITIVE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_COGNITIVE_TOKEN"), reason="AZURE_COGNITIVE_TOKEN not set")

def test_azure_cognitive_note_round_trip():
    async def _run():
        a = AzureCognitiveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-cognitive-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_COGNITIVE_TOKEN"), reason="AZURE_COGNITIVE_TOKEN not set")

def test_azure_cognitive_note_health():
    async def _run():
        a = AzureCognitiveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
