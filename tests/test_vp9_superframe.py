import asyncio, os
import pytest
from picard.adapters.vp9_superframe_adapter import Vp9SuperframeAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VP9_SUPERFRAME_API_TOKEN"),
    reason="VP9_SUPERFRAME_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VP9_SUPERFRAME_API_TOKEN"), reason="VP9_SUPERFRAME_API_TOKEN not set")


def test_vp9_superframe_round_trip():
    async def _run():
        a = Vp9SuperframeAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vp9-superframe"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VP9_SUPERFRAME_API_TOKEN"), reason="VP9_SUPERFRAME_API_TOKEN not set")


def test_vp9_superframe_health():
    async def _run():
        a = Vp9SuperframeAdapter()
        assert await a.health_check()
    asyncio.run(_run())
