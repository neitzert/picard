import asyncio, os
import pytest
from picard.adapters.dolphin_imaging_note_adapter import DolphinImagingNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DOLPHIN_IMAGING_TOKEN"),
    reason="DOLPHIN_IMAGING_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DOLPHIN_IMAGING_TOKEN"), reason="DOLPHIN_IMAGING_TOKEN not set")


def test_dolphin_imaging_note_round_trip():
    async def _run():
        a = DolphinImagingNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dolphin-imaging-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DOLPHIN_IMAGING_TOKEN"), reason="DOLPHIN_IMAGING_TOKEN not set")


def test_dolphin_imaging_note_health():
    async def _run():
        a = DolphinImagingNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
