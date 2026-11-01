import asyncio, os
import pytest
from picard.adapters.planergy_note_adapter import PlanergyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PLANERGY_TOKEN"),
    reason="PLANERGY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PLANERGY_TOKEN"), reason="PLANERGY_TOKEN not set")


def test_planergy_note_round_trip():
    async def _run():
        a = PlanergyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "planergy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PLANERGY_TOKEN"), reason="PLANERGY_TOKEN not set")


def test_planergy_note_health():
    async def _run():
        a = PlanergyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
