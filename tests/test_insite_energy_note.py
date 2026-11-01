import asyncio, os
import pytest
from picard.adapters.insite_energy_note_adapter import InsiteEnergyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INSITE_ENERGY_TOKEN"),
    reason="INSITE_ENERGY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("INSITE_ENERGY_TOKEN"), reason="INSITE_ENERGY_TOKEN not set")


def test_insite_energy_note_round_trip():
    async def _run():
        a = InsiteEnergyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "insite-energy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("INSITE_ENERGY_TOKEN"), reason="INSITE_ENERGY_TOKEN not set")


def test_insite_energy_note_health():
    async def _run():
        a = InsiteEnergyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
