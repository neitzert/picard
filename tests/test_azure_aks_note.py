import asyncio, os
import pytest
from picard.adapters.azure_aks_note_adapter import AzureAksNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_AKS_TOKEN"),
    reason="AZURE_AKS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_AKS_TOKEN"), reason="AZURE_AKS_TOKEN not set")

def test_azure_aks_note_round_trip():
    async def _run():
        a = AzureAksNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-aks-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_AKS_TOKEN"), reason="AZURE_AKS_TOKEN not set")

def test_azure_aks_note_health():
    async def _run():
        a = AzureAksNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
