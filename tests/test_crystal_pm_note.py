import asyncio, os
import pytest
from picard.adapters.crystal_pm_note_adapter import CrystalPmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CRYSTAL_PM_TOKEN"),
    reason="CRYSTAL_PM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CRYSTAL_PM_TOKEN"), reason="CRYSTAL_PM_TOKEN not set")


def test_crystal_pm_note_round_trip():
    async def _run():
        a = CrystalPmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "crystal-pm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CRYSTAL_PM_TOKEN"), reason="CRYSTAL_PM_TOKEN not set")


def test_crystal_pm_note_health():
    async def _run():
        a = CrystalPmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
