import asyncio, os
import pytest
from picard.adapters.teams_message_note_adapter import TeamsMessageNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TEAMS_MESSAGE_TOKEN"),
    reason="TEAMS_MESSAGE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TEAMS_MESSAGE_TOKEN"), reason="TEAMS_MESSAGE_TOKEN not set")


def test_teams_message_note_round_trip():
    async def _run():
        a = TeamsMessageNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "teams-message-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TEAMS_MESSAGE_TOKEN"), reason="TEAMS_MESSAGE_TOKEN not set")


def test_teams_message_note_health():
    async def _run():
        a = TeamsMessageNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
