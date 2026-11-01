import asyncio, os
import pytest
from picard.adapters.praxis_emr_note_adapter import PraxisEmrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PRAXIS_EMR_TOKEN"),
    reason="PRAXIS_EMR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PRAXIS_EMR_TOKEN"), reason="PRAXIS_EMR_TOKEN not set")


def test_praxis_emr_note_round_trip():
    async def _run():
        a = PraxisEmrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "praxis-emr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PRAXIS_EMR_TOKEN"), reason="PRAXIS_EMR_TOKEN not set")


def test_praxis_emr_note_health():
    async def _run():
        a = PraxisEmrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
