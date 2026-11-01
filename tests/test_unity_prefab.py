import asyncio, os
import pytest
from picard.adapters.unity_prefab_adapter import UnityPrefabAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("UNITY_PREFAB_API_TOKEN"),
    reason="UNITY_PREFAB_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("UNITY_PREFAB_API_TOKEN"), reason="UNITY_PREFAB_API_TOKEN not set")


def test_unity_prefab_round_trip():
    async def _run():
        a = UnityPrefabAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "unity-prefab"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("UNITY_PREFAB_API_TOKEN"), reason="UNITY_PREFAB_API_TOKEN not set")


def test_unity_prefab_health():
    async def _run():
        a = UnityPrefabAdapter()
        assert await a.health_check()
    asyncio.run(_run())
