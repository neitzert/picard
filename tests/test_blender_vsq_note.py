import asyncio, os
import pytest
from picard.adapters.blender_vsq_note_adapter import BlenderVsqNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BLENDER_VSQ_TOKEN"),
    reason="BLENDER_VSQ_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BLENDER_VSQ_TOKEN"), reason="BLENDER_VSQ_TOKEN not set")


def test_blender_vsq_note_round_trip():
    async def _run():
        a = BlenderVsqNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "blender-vsq-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BLENDER_VSQ_TOKEN"), reason="BLENDER_VSQ_TOKEN not set")


def test_blender_vsq_note_health():
    async def _run():
        a = BlenderVsqNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
