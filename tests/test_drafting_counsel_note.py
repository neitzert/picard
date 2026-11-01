import asyncio, os
import pytest
from picard.adapters.drafting_counsel_note_adapter import DraftingCounselNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DRAFTING_COUNSEL_TOKEN"),
    reason="DRAFTING_COUNSEL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DRAFTING_COUNSEL_TOKEN"), reason="DRAFTING_COUNSEL_TOKEN not set")


def test_drafting_counsel_note_round_trip():
    async def _run():
        a = DraftingCounselNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "drafting-counsel-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DRAFTING_COUNSEL_TOKEN"), reason="DRAFTING_COUNSEL_TOKEN not set")


def test_drafting_counsel_note_health():
    async def _run():
        a = DraftingCounselNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
