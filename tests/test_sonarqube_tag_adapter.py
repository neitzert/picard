"""Tests for sonarqube_tag_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("SONARQUBE_URL"),
    reason="SONARQUBE_URL not set",
)

from picard.adapters.sonarqube_tag_adapter import SonarqubeTagAdapter

CHUNK = "PCHK:2:sonarmanifest001:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return SonarqubeTagAdapter(
        sonar_url=os.getenv("SONARQUBE_URL", ""),
        sonar_token=os.getenv("SONARQUBE_TOKEN", ""),
        project_key=os.getenv("SONARQUBE_PROJECT_KEY", "picard-store"),
    )


def test_roundtrip(adapter):
    async def run():
        ref = await adapter.write_chunk(CHUNK)
        result = await adapter.read_chunk(ref)
        assert result == CHUNK
    asyncio.run(run())


def test_health_check(adapter):
    async def run():
        return await adapter.health_check()
    asyncio.run(run())
