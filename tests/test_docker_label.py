import asyncio, os
import pytest
from picard.adapters.docker_label_adapter import DockerLabelAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DOCKER_HOST"),
    reason="DOCKER_HOST not set",
)



@pytest.mark.skipif(not os.getenv("DOCKER_LABEL_TOKEN"), reason="DOCKER_LABEL_TOKEN not set")


def test_docker_label_round_trip():
    async def _run():
        a = DockerLabelAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "docker-label"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DOCKER_LABEL_TOKEN"), reason="DOCKER_LABEL_TOKEN not set")


def test_docker_label_health():
    async def _run():
        a = DockerLabelAdapter()
        assert await a.health_check()
    asyncio.run(_run())
