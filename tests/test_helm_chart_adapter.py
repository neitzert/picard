"""Tests for HelmChartAdapter."""
import os
import shutil
import pytest
from picard.adapters.helm_chart_adapter import HelmChartAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("HELM_REGISTRY") or not shutil.which("helm"),
    reason="HELM_REGISTRY not set or helm not installed",
)

CHUNK = "PCHK:2:test-manifest:0:0:1:dGVzdA"


@pytest.fixture
async def adapter():
    a = HelmChartAdapter(
        oci_registry=os.getenv("HELM_REGISTRY", ""),
        username=os.getenv("HELM_USERNAME", ""),
        password=os.getenv("HELM_PASSWORD", ""),
    )
    yield a
    await a.close()


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "helm-chart"
    result = await adapter.read_chunk(ref)
    assert result == CHUNK
