import asyncio, os
import pytest
from picard.adapters.service_fusion_note_adapter import ServiceFusionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SERVICE_FUSION_TOKEN"),
    reason="SERVICE_FUSION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SERVICE_FUSION_TOKEN"), reason="SERVICE_FUSION_TOKEN not set")


def test_service_fusion_note_round_trip():
    async def _run():
        a = ServiceFusionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "service-fusion-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SERVICE_FUSION_TOKEN"), reason="SERVICE_FUSION_TOKEN not set")


def test_service_fusion_note_health():
    async def _run():
        a = ServiceFusionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
