"""Tests for jenkins_build_desc_adapter."""
import os
import asyncio
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("JENKINS_URL"),
    reason="JENKINS_URL not set",
)

from picard.adapters.jenkins_build_desc_adapter import JenkinsBuildDescAdapter

CHUNK = "PCHK:2:jenkinsmanifest:0:0:1:aGVsbG93b3JsZA=="


@pytest.fixture
def adapter():
    return JenkinsBuildDescAdapter(
        jenkins_url=os.getenv("JENKINS_URL", ""),
        username=os.getenv("JENKINS_USERNAME", ""),
        api_token=os.getenv("JENKINS_API_TOKEN", ""),
        job_name=os.getenv("JENKINS_JOB_NAME", "picard-store"),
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
