import asyncio, os
import pytest
from picard.adapters.pacman_description_adapter import PacmanDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PACMAN_TOKEN"),
    reason="PACMAN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PACMAN_TOKEN"), reason="PACMAN_TOKEN not set")


def test_pacman_description_round_trip():
    async def _run():
        a = PacmanDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pacman-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PACMAN_TOKEN"), reason="PACMAN_TOKEN not set")


def test_pacman_description_health():
    async def _run():
        a = PacmanDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
