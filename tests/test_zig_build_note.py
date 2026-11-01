import asyncio, os
import pytest
from picard.adapters.zig_build_note_adapter import ZigBuildNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZIG_BUILD_TOKEN"),
    reason="ZIG_BUILD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ZIG_BUILD_TOKEN"), reason="ZIG_BUILD_TOKEN not set")

def test_zig_build_note_round_trip():
    async def _run():
        a = ZigBuildNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zig-build-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ZIG_BUILD_TOKEN"), reason="ZIG_BUILD_TOKEN not set")

def test_zig_build_note_health():
    async def _run():
        a = ZigBuildNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
