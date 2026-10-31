"""Tests for comet_experiment_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("COMET_API_KEY"),
    reason="COMET_API_KEY not set",
)

from picard.adapters.comet_experiment_adapter import CometExperimentAdapter

CHUNK = "PCHK:2:cometmanifest001:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return CometExperimentAdapter(
        api_key=os.getenv("COMET_API_KEY", ""),
        project_name=os.getenv("COMET_PROJECT", "picard-test"),
        workspace=os.getenv("COMET_WORKSPACE", ""),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_health_check():
    async def run():
        return await CometExperimentAdapter().health_check()
    assert asyncio.run(run())
