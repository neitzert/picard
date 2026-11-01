import asyncio, os
import pytest
from picard.adapters.anchor_fm_note_adapter import AnchorFmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ANCHOR_FM_TOKEN"),
    reason="ANCHOR_FM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ANCHOR_FM_TOKEN"), reason="ANCHOR_FM_TOKEN not set")


def test_anchor_fm_note_round_trip():
    async def _run():
        a = AnchorFmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "anchor-fm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ANCHOR_FM_TOKEN"), reason="ANCHOR_FM_TOKEN not set")


def test_anchor_fm_note_health():
    async def _run():
        a = AnchorFmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
