import asyncio, os
import pytest
from picard.adapters.revel_systems_note_adapter import RevelSystemsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REVEL_SYSTEMS_TOKEN"),
    reason="REVEL_SYSTEMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("REVEL_SYSTEMS_TOKEN"), reason="REVEL_SYSTEMS_TOKEN not set")


def test_revel_systems_note_round_trip():
    async def _run():
        a = RevelSystemsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "revel-systems-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("REVEL_SYSTEMS_TOKEN"), reason="REVEL_SYSTEMS_TOKEN not set")


def test_revel_systems_note_health():
    async def _run():
        a = RevelSystemsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
