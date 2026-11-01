import asyncio, os
import pytest
from picard.adapters.elnote_lab_note_adapter import ElnoteLabNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ELNOTE_LAB_TOKEN"),
    reason="ELNOTE_LAB_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ELNOTE_LAB_TOKEN"), reason="ELNOTE_LAB_TOKEN not set")


def test_elnote_lab_note_round_trip():
    async def _run():
        a = ElnoteLabNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "elnote-lab-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ELNOTE_LAB_TOKEN"), reason="ELNOTE_LAB_TOKEN not set")


def test_elnote_lab_note_health():
    async def _run():
        a = ElnoteLabNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
