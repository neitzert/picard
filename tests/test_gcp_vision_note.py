import asyncio, os
import pytest
from picard.adapters.gcp_vision_note_adapter import GcpVisionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_VISION_TOKEN"),
    reason="GCP_VISION_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_VISION_TOKEN"), reason="GCP_VISION_TOKEN not set")

def test_gcp_vision_note_round_trip():
    async def _run():
        a = GcpVisionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-vision-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_VISION_TOKEN"), reason="GCP_VISION_TOKEN not set")

def test_gcp_vision_note_health():
    async def _run():
        a = GcpVisionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
