import asyncio, os
import pytest
from picard.adapters.spinnaker_stage_note_adapter import SpinnakerStageNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPI_BUS_NUMBER"),
    reason="SPI_BUS_NUMBER not set",
)



@pytest.mark.skipif(not os.getenv("SPINNAKER_STAGE_TOKEN"), reason="SPINNAKER_STAGE_TOKEN not set")


def test_spinnaker_stage_note_round_trip():
    async def _run():
        a = SpinnakerStageNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "spinnaker-stage-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SPINNAKER_STAGE_TOKEN"), reason="SPINNAKER_STAGE_TOKEN not set")


def test_spinnaker_stage_note_health():
    async def _run():
        a = SpinnakerStageNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
