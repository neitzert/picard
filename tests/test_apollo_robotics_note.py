import asyncio, os
import pytest
from picard.adapters.apollo_robotics_note_adapter import ApolloRoboticsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("APOLLO_ROBOTICS_TOKEN"),
    reason="APOLLO_ROBOTICS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("APOLLO_ROBOTICS_TOKEN"), reason="APOLLO_ROBOTICS_TOKEN not set")

def test_apollo_robotics_note_round_trip():
    async def _run():
        a = ApolloRoboticsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "apollo-robotics-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("APOLLO_ROBOTICS_TOKEN"), reason="APOLLO_ROBOTICS_TOKEN not set")

def test_apollo_robotics_note_health():
    async def _run():
        a = ApolloRoboticsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
