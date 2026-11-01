import asyncio, os
import pytest
from picard.adapters.unreal_umap_adapter import UnrealUmapAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("UNREAL_UMAP_TOKEN"),
    reason="UNREAL_UMAP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("UNREAL_UMAP_TOKEN"), reason="UNREAL_UMAP_TOKEN not set")


def test_unreal_umap_round_trip():
    async def _run():
        a = UnrealUmapAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "unreal-umap"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UNREAL_UMAP_TOKEN"), reason="UNREAL_UMAP_TOKEN not set")


def test_unreal_umap_health():
    async def _run():
        a = UnrealUmapAdapter()
        assert await a.health_check()
    asyncio.run(_run())
