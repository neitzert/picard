import asyncio, os
import pytest
from picard.adapters.p2_energy_note_adapter import P2EnergyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("P2_ENERGY_TOKEN"),
    reason="P2_ENERGY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("P2_ENERGY_TOKEN"), reason="P2_ENERGY_TOKEN not set")


def test_p2_energy_note_round_trip():
    async def _run():
        a = P2EnergyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "p2-energy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("P2_ENERGY_TOKEN"), reason="P2_ENERGY_TOKEN not set")


def test_p2_energy_note_health():
    async def _run():
        a = P2EnergyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
