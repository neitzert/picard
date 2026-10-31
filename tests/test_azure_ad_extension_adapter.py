"""Tests for AzureAdExtensionAdapter."""
import os
import pytest
from picard.adapters.azure_ad_extension_adapter import AzureAdExtensionAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("AZURE_TENANT_ID"),
    reason="AZURE_TENANT_ID not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdC1jaHVuay1kYXRh"


@pytest.fixture
async def adapter():
    a = AzureAdExtensionAdapter(
        tenant_id=os.getenv("AZURE_TENANT_ID", ""),
        client_id=os.getenv("AZURE_CLIENT_ID", ""),
        client_secret=os.getenv("AZURE_CLIENT_SECRET", ""),
        app_object_id=os.getenv("AZURE_APP_OBJECT_ID", "picardapp"),
        user_id=os.getenv("AZURE_USER_ID", ""),
    )
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "azure-ad-extension"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
