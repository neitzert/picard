"""Tests for CratesDescriptionAdapter."""
import os
import pytest
from picard.adapters.crates_description_adapter import CratesDescriptionAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("CRATES_IO_TOKEN"),
    reason="CRATES_IO_TOKEN not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = CratesDescriptionAdapter(api_token=os.getenv("CRATES_IO_TOKEN", ""))
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "crates-description"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
