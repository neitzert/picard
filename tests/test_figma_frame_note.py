import asyncio, os
import pytest
from picard.adapters.figma_frame_note_adapter import FigmaFrameNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIGMA_FRAME_TOKEN"),
    reason="FIGMA_FRAME_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FIGMA_FRAME_TOKEN"), reason="FIGMA_FRAME_TOKEN not set")

def test_figma_frame_note_round_trip():
    async def _run():
        a = FigmaFrameNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "figma-frame-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FIGMA_FRAME_TOKEN"), reason="FIGMA_FRAME_TOKEN not set")

def test_figma_frame_note_health():
    async def _run():
        a = FigmaFrameNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
