import asyncio, os
import pytest
from picard.adapters.r_roxygen_adapter import RRoxygenAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("R_ROXYGEN_TOKEN"),
    reason="R_ROXYGEN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("R_ROXYGEN_TOKEN"), reason="R_ROXYGEN_TOKEN not set")


def test_r_roxygen_round_trip():
    async def _run():
        a = RRoxygenAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "r-roxygen"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("R_ROXYGEN_TOKEN"), reason="R_ROXYGEN_TOKEN not set")


def test_r_roxygen_health():
    async def _run():
        a = RRoxygenAdapter()
        assert await a.health_check()
    asyncio.run(_run())
