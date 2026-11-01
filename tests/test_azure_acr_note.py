import asyncio, os
import pytest
from picard.adapters.azure_acr_note_adapter import AzureAcrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_ACR_TOKEN"),
    reason="AZURE_ACR_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_ACR_TOKEN"), reason="AZURE_ACR_TOKEN not set")

def test_azure_acr_note_round_trip():
    async def _run():
        a = AzureAcrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-acr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_ACR_TOKEN"), reason="AZURE_ACR_TOKEN not set")

def test_azure_acr_note_health():
    async def _run():
        a = AzureAcrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
