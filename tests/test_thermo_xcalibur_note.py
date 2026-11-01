import asyncio, os
import pytest
from picard.adapters.thermo_xcalibur_note_adapter import ThermoXcaliburNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("THERMO_XCALIBUR_TOKEN"),
    reason="THERMO_XCALIBUR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("THERMO_XCALIBUR_TOKEN"), reason="THERMO_XCALIBUR_TOKEN not set")


def test_thermo_xcalibur_note_round_trip():
    async def _run():
        a = ThermoXcaliburNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "thermo-xcalibur-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("THERMO_XCALIBUR_TOKEN"), reason="THERMO_XCALIBUR_TOKEN not set")


def test_thermo_xcalibur_note_health():
    async def _run():
        a = ThermoXcaliburNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
