import asyncio, os
import pytest
from picard.adapters.cocoapods_description_adapter import CocoapodsDescriptionAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COCOAPODS_TOKEN"),
    reason="COCOAPODS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COCOAPODS_TOKEN"), reason="COCOAPODS_TOKEN not set")


def test_cocoapods_description_round_trip():
    async def _run():
        a = CocoapodsDescriptionAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cocoapods-description"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COCOAPODS_TOKEN"), reason="COCOAPODS_TOKEN not set")


def test_cocoapods_description_health():
    async def _run():
        a = CocoapodsDescriptionAdapter()
        assert await a.health_check()
    asyncio.run(_run())
