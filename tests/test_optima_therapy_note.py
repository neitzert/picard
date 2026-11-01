import asyncio, os
import pytest
from picard.adapters.optima_therapy_note_adapter import OptimaTherapyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OPTIMA_THERAPY_TOKEN"),
    reason="OPTIMA_THERAPY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OPTIMA_THERAPY_TOKEN"), reason="OPTIMA_THERAPY_TOKEN not set")


def test_optima_therapy_note_round_trip():
    async def _run():
        a = OptimaTherapyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "optima-therapy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OPTIMA_THERAPY_TOKEN"), reason="OPTIMA_THERAPY_TOKEN not set")


def test_optima_therapy_note_health():
    async def _run():
        a = OptimaTherapyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
