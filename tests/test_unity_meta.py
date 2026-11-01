import asyncio, os
import pytest
from picard.adapters.unity_meta_adapter import UnityMetaAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("UNITY_META_API_TOKEN"),
    reason="UNITY_META_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("UNITY_META_API_TOKEN"), reason="UNITY_META_API_TOKEN not set")


def test_unity_meta_round_trip():
    async def _run():
        a = UnityMetaAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "unity-meta"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UNITY_META_API_TOKEN"), reason="UNITY_META_API_TOKEN not set")


def test_unity_meta_health():
    async def _run():
        a = UnityMetaAdapter()
        assert await a.health_check()
    asyncio.run(_run())
