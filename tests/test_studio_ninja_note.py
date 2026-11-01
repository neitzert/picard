import asyncio, os
import pytest
from picard.adapters.studio_ninja_note_adapter import StudioNinjaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STUDIO_NINJA_TOKEN"),
    reason="STUDIO_NINJA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("STUDIO_NINJA_TOKEN"), reason="STUDIO_NINJA_TOKEN not set")


def test_studio_ninja_note_round_trip():
    async def _run():
        a = StudioNinjaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "studio-ninja-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("STUDIO_NINJA_TOKEN"), reason="STUDIO_NINJA_TOKEN not set")


def test_studio_ninja_note_health():
    async def _run():
        a = StudioNinjaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
