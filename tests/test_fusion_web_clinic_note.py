import asyncio, os
import pytest
from picard.adapters.fusion_web_clinic_note_adapter import FusionWebClinicNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FUSION_WEB_CLINIC_TOKEN"),
    reason="FUSION_WEB_CLINIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FUSION_WEB_CLINIC_TOKEN"), reason="FUSION_WEB_CLINIC_TOKEN not set")


def test_fusion_web_clinic_note_round_trip():
    async def _run():
        a = FusionWebClinicNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fusion-web-clinic-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FUSION_WEB_CLINIC_TOKEN"), reason="FUSION_WEB_CLINIC_TOKEN not set")


def test_fusion_web_clinic_note_health():
    async def _run():
        a = FusionWebClinicNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
