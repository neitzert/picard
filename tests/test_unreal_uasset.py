import asyncio, os
import pytest
from picard.adapters.unreal_uasset_adapter import UnrealUassetAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SSE_URL"),
    reason="SSE_URL not set",
)



@pytest.mark.skipif(not os.getenv("UNREAL_UASSET_TOKEN"), reason="UNREAL_UASSET_TOKEN not set")


def test_unreal_uasset_round_trip():
    async def _run():
        a = UnrealUassetAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "unreal-uasset"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UNREAL_UASSET_TOKEN"), reason="UNREAL_UASSET_TOKEN not set")


def test_unreal_uasset_health():
    async def _run():
        a = UnrealUassetAdapter()
        assert await a.health_check()
    asyncio.run(_run())
