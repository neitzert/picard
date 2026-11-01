import asyncio, os
import pytest
from picard.adapters.godot_tres_adapter import GodotTresAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GODOT_TRES_API_TOKEN"),
    reason="GODOT_TRES_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GODOT_TRES_API_TOKEN"), reason="GODOT_TRES_API_TOKEN not set")


def test_godot_tres_round_trip():
    async def _run():
        a = GodotTresAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "godot-tres"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GODOT_TRES_API_TOKEN"), reason="GODOT_TRES_API_TOKEN not set")


def test_godot_tres_health():
    async def _run():
        a = GodotTresAdapter()
        assert await a.health_check()
    asyncio.run(_run())
