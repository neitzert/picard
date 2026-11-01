import asyncio, os
import pytest
from picard.adapters.acuity_scheduling_note_adapter import AcuitySchedulingNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ACUITY_SCHEDULING_TOKEN"),
    reason="ACUITY_SCHEDULING_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ACUITY_SCHEDULING_TOKEN"), reason="ACUITY_SCHEDULING_TOKEN not set")


def test_acuity_scheduling_note_round_trip():
    async def _run():
        a = AcuitySchedulingNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "acuity-scheduling-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ACUITY_SCHEDULING_TOKEN"), reason="ACUITY_SCHEDULING_TOKEN not set")


def test_acuity_scheduling_note_health():
    async def _run():
        a = AcuitySchedulingNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
