import asyncio, os
import pytest
from picard.adapters.azure_form_recognizer_note_adapter import AzureFormRecognizerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_FORM_RECOGNIZER_TOKEN"),
    reason="AZURE_FORM_RECOGNIZER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_FORM_RECOGNIZER_TOKEN"), reason="AZURE_FORM_RECOGNIZER_TOKEN not set")

def test_azure_form_recognizer_note_round_trip():
    async def _run():
        a = AzureFormRecognizerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-form-recognizer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_FORM_RECOGNIZER_TOKEN"), reason="AZURE_FORM_RECOGNIZER_TOKEN not set")

def test_azure_form_recognizer_note_health():
    async def _run():
        a = AzureFormRecognizerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
