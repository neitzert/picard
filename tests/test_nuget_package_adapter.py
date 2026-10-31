"""Tests for NugetPackageAdapter."""
import os
import pytest
from picard.adapters.nuget_package_adapter import NugetPackageAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("NUGET_API_KEY"),
    reason="NUGET_API_KEY not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = NugetPackageAdapter(api_key=os.getenv("NUGET_API_KEY", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "nuget-package"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
