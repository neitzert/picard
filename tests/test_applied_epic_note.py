import asyncio, os
import pytest
from picard.adapters.applied_epic_note_adapter import AppliedEpicNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("APPLIED_EPIC_TOKEN"),
    reason="APPLIED_EPIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("APPLIED_EPIC_TOKEN"), reason="APPLIED_EPIC_TOKEN not set")


def test_applied_epic_note_round_trip():
    async def _run():
        a = AppliedEpicNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "applied-epic-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("APPLIED_EPIC_TOKEN"), reason="APPLIED_EPIC_TOKEN not set")


def test_applied_epic_note_health():
    async def _run():
        a = AppliedEpicNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
