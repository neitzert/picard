import asyncio, os
import pytest
from picard.adapters.hippo_insurance_note_adapter import HippoInsuranceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IPP_PRINTER"),
    reason="IPP_PRINTER not set",
)


@pytest.mark.skipif(not os.getenv("HIPPO_INSURANCE_TOKEN"), reason="HIPPO_INSURANCE_TOKEN not set")

def test_hippo_insurance_note_round_trip():
    async def _run():
        a = HippoInsuranceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hippo-insurance-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HIPPO_INSURANCE_TOKEN"), reason="HIPPO_INSURANCE_TOKEN not set")

def test_hippo_insurance_note_health():
    async def _run():
        a = HippoInsuranceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
