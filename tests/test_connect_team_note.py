import asyncio, os
import pytest
from picard.adapters.connect_team_note_adapter import ConnectTeamNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CONNECT_TEAM_TOKEN"),
    reason="CONNECT_TEAM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CONNECT_TEAM_TOKEN"), reason="CONNECT_TEAM_TOKEN not set")


def test_connect_team_note_round_trip():
    async def _run():
        a = ConnectTeamNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "connect-team-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CONNECT_TEAM_TOKEN"), reason="CONNECT_TEAM_TOKEN not set")


def test_connect_team_note_health():
    async def _run():
        a = ConnectTeamNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
