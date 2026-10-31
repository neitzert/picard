"""Tests for PubPackageAdapter."""
import os
import pytest
from picard.adapters.pub_package_adapter import PubPackageAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("PUB_API_TOKEN"),
    reason="PUB_API_TOKEN not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = PubPackageAdapter(api_token=os.getenv("PUB_API_TOKEN", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "pub-package"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
