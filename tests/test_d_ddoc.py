import asyncio, os
import pytest
from picard.adapters.d_ddoc_adapter import DDdocAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("D_DDOC_TOKEN"),
    reason="D_DDOC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("D_DDOC_TOKEN"), reason="D_DDOC_TOKEN not set")


def test_d_ddoc_round_trip():
    async def _run():
        a = DDdocAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "d-ddoc"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("D_DDOC_TOKEN"), reason="D_DDOC_TOKEN not set")


def test_d_ddoc_health():
    async def _run():
        a = DDdocAdapter()
        assert await a.health_check()
    asyncio.run(_run())
