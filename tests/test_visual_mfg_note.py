import asyncio, os
import pytest
from picard.adapters.visual_mfg_note_adapter import VisualMfgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VISUAL_MFG_TOKEN"),
    reason="VISUAL_MFG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VISUAL_MFG_TOKEN"), reason="VISUAL_MFG_TOKEN not set")


def test_visual_mfg_note_round_trip():
    async def _run():
        a = VisualMfgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "visual-mfg-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VISUAL_MFG_TOKEN"), reason="VISUAL_MFG_TOKEN not set")


def test_visual_mfg_note_health():
    async def _run():
        a = VisualMfgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
