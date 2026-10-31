"""Tests for NpmPackageAdapter."""
import os
import pytest
from picard.adapters.npm_package_adapter import NpmPackageAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("NPM_TOKEN"),
    reason="NPM_TOKEN not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = NpmPackageAdapter(npm_token=os.getenv("NPM_TOKEN", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "npm-package"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
