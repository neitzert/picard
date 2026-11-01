import asyncio, os
import pytest
from picard.adapters.pivotal_tracker_note_adapter import PivotalTrackerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIVOTAL_TRACKER_TOKEN"),
    reason="PIVOTAL_TRACKER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PIVOTAL_TRACKER_TOKEN"), reason="PIVOTAL_TRACKER_TOKEN not set")

def test_pivotal_tracker_note_round_trip():
    async def _run():
        a = PivotalTrackerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pivotal-tracker-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PIVOTAL_TRACKER_TOKEN"), reason="PIVOTAL_TRACKER_TOKEN not set")

def test_pivotal_tracker_note_health():
    async def _run():
        a = PivotalTrackerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
