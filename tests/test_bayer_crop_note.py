import asyncio, os
import pytest
from picard.adapters.bayer_crop_note_adapter import BayerCropNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BAYER_CROP_TOKEN"),
    reason="BAYER_CROP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BAYER_CROP_TOKEN"), reason="BAYER_CROP_TOKEN not set")

def test_bayer_crop_note_round_trip():
    async def _run():
        a = BayerCropNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bayer-crop-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BAYER_CROP_TOKEN"), reason="BAYER_CROP_TOKEN not set")

def test_bayer_crop_note_health():
    async def _run():
        a = BayerCropNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
