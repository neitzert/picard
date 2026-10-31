"""Tests for PypiDescriptionAdapter."""
import os
import pytest
from picard.adapters.pypi_description_adapter import PypiDescriptionAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("PYPI_API_TOKEN"),
    reason="PYPI_API_TOKEN not set (uses TestPyPI by default)",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = PypiDescriptionAdapter(api_token=os.getenv("PYPI_API_TOKEN", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "pypi-description"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
