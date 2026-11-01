import asyncio, os
import pytest
from picard.adapters.isaac_sim_note_adapter import IsaacSimNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ISAAC_SIM_NOTE_API_TOKEN"),
    reason="ISAAC_SIM_NOTE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ISAAC_SIM_NOTE_API_TOKEN"), reason="ISAAC_SIM_NOTE_API_TOKEN not set")

def test_isaac_sim_note_round_trip():
    async def _run():
        a = IsaacSimNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "isaac-sim-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ISAAC_SIM_NOTE_API_TOKEN"), reason="ISAAC_SIM_NOTE_API_TOKEN not set")

def test_isaac_sim_note_health():
    async def _run():
        a = IsaacSimNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
