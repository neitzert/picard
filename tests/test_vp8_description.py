import asyncio, os
import pytest
from picard.adapters.vp8_description_adapter import Vp8DescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VP8_TOKEN"),
    reason="VP8_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VP8_TOKEN"), reason="VP8_TOKEN not set")


def test_vp8_description_round_trip():
    async def _run():
        a = Vp8DescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vp8-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VP8_TOKEN"), reason="VP8_TOKEN not set")


def test_vp8_description_health():
    async def _run():
        a = Vp8DescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
