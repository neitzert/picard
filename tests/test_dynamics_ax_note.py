import asyncio, os
import pytest
from picard.adapters.dynamics_ax_note_adapter import DynamicsAxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DYNAMICS_AX_TOKEN"),
    reason="DYNAMICS_AX_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DYNAMICS_AX_TOKEN"), reason="DYNAMICS_AX_TOKEN not set")

def test_dynamics_ax_note_round_trip():
    async def _run():
        a = DynamicsAxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dynamics-ax-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DYNAMICS_AX_TOKEN"), reason="DYNAMICS_AX_TOKEN not set")

def test_dynamics_ax_note_health():
    async def _run():
        a = DynamicsAxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
