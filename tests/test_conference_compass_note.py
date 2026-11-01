import asyncio, os
import pytest
from picard.adapters.conference_compass_note_adapter import ConferenceCompassNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CONFERENCE_COMPASS_TOKEN"),
    reason="CONFERENCE_COMPASS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CONFERENCE_COMPASS_TOKEN"), reason="CONFERENCE_COMPASS_TOKEN not set")

def test_conference_compass_note_round_trip():
    async def _run():
        a = ConferenceCompassNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "conference-compass-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CONFERENCE_COMPASS_TOKEN"), reason="CONFERENCE_COMPASS_TOKEN not set")

def test_conference_compass_note_health():
    async def _run():
        a = ConferenceCompassNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
