"""Tests for DockerHubDescAdapter."""
import os
import pytest
from picard.adapters.docker_hub_desc_adapter import DockerHubDescAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("DOCKERHUB_USERNAME"),
    reason="DOCKERHUB_USERNAME not set",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = DockerHubDescAdapter(
        username=os.getenv("DOCKERHUB_USERNAME", ""),
        password=os.getenv("DOCKERHUB_PASSWORD", ""),
    )
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "docker-hub-desc"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
    await adapter.delete_chunk(ref)
