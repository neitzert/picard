"""Tests for neptune_metadata_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("NEPTUNE_API_TOKEN"),
    reason="NEPTUNE_API_TOKEN not set",
)

from picard.adapters.neptune_metadata_adapter import NeptuneMetadataAdapter

CHUNK = "PCHK:2:neptunemanifest:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return NeptuneMetadataAdapter(
        api_token=os.getenv("NEPTUNE_API_TOKEN", ""),
        project=os.getenv("NEPTUNE_PROJECT", "workspace/picard-test"),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_health_check():
    async def run():
        return await NeptuneMetadataAdapter().health_check()
    assert asyncio.run(run())
