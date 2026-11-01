import asyncio, os
import pytest
from picard.adapters.dcs_world_note_adapter import DcsWorldNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DCS_WORLD_TOKEN"),
    reason="DCS_WORLD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DCS_WORLD_TOKEN"), reason="DCS_WORLD_TOKEN not set")

def test_dcs_world_note_round_trip():
    async def _run():
        a = DcsWorldNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dcs-world-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DCS_WORLD_TOKEN"), reason="DCS_WORLD_TOKEN not set")

def test_dcs_world_note_health():
    async def _run():
        a = DcsWorldNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
