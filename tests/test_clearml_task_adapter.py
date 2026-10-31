"""Tests for clearml_task_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("CLEARML_API_HOST"),
    reason="CLEARML_API_HOST not set",
)

from picard.adapters.clearml_task_adapter import ClearmlTaskAdapter

CHUNK = "PCHK:2:clearmlmanifest:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return ClearmlTaskAdapter(
        api_host=os.getenv("CLEARML_API_HOST", ""),
        api_access_key=os.getenv("CLEARML_ACCESS_KEY", ""),
        api_secret_key=os.getenv("CLEARML_SECRET_KEY", ""),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_health_check():
    async def run():
        return await ClearmlTaskAdapter().health_check()
    assert asyncio.run(run())
