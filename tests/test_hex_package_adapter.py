"""Tests for HexPackageAdapter."""
import os
import pytest
from picard.adapters.hex_package_adapter import HexPackageAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("HEX_API_KEY"),
    reason="HEX_API_KEY not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = HexPackageAdapter(api_key=os.getenv("HEX_API_KEY", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "hex-package"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
