import asyncio, os
import pytest
from picard.adapters.flv_onmeta_adapter import FlvOnmetaAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FLV_ONMETA_TOKEN"),
    reason="FLV_ONMETA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FLV_ONMETA_TOKEN"), reason="FLV_ONMETA_TOKEN not set")


def test_flv_onmeta_round_trip():
    async def _run():
        a = FlvOnmetaAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "flv-onmeta"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FLV_ONMETA_TOKEN"), reason="FLV_ONMETA_TOKEN not set")


def test_flv_onmeta_health():
    async def _run():
        a = FlvOnmetaAdapter()
        assert await a.health_check()
    asyncio.run(_run())
