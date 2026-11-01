import asyncio, os
import pytest
from picard.adapters.azure_service_fabric_note_adapter import AzureServiceFabricNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_SERVICE_FABRIC_TOKEN"),
    reason="AZURE_SERVICE_FABRIC_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AZURE_SERVICE_FABRIC_TOKEN"), reason="AZURE_SERVICE_FABRIC_TOKEN not set")

def test_azure_service_fabric_note_round_trip():
    async def _run():
        a = AzureServiceFabricNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "azure-service-fabric-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AZURE_SERVICE_FABRIC_TOKEN"), reason="AZURE_SERVICE_FABRIC_TOKEN not set")

def test_azure_service_fabric_note_health():
    async def _run():
        a = AzureServiceFabricNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
