import asyncio, os
import pytest
from picard.adapters.planning_pod_note_adapter import PlanningPodNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PLANNING_POD_TOKEN"),
    reason="PLANNING_POD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PLANNING_POD_TOKEN"), reason="PLANNING_POD_TOKEN not set")

def test_planning_pod_note_round_trip():
    async def _run():
        a = PlanningPodNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "planning-pod-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PLANNING_POD_TOKEN"), reason="PLANNING_POD_TOKEN not set")

def test_planning_pod_note_health():
    async def _run():
        a = PlanningPodNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
