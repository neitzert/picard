import asyncio, os
import pytest
from picard.adapters.pie_insurance_note_adapter import PieInsuranceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIE_INSURANCE_TOKEN"),
    reason="PIE_INSURANCE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PIE_INSURANCE_TOKEN"), reason="PIE_INSURANCE_TOKEN not set")

def test_pie_insurance_note_round_trip():
    async def _run():
        a = PieInsuranceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pie-insurance-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PIE_INSURANCE_TOKEN"), reason="PIE_INSURANCE_TOKEN not set")

def test_pie_insurance_note_health():
    async def _run():
        a = PieInsuranceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
