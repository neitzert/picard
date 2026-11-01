import asyncio, os
import pytest
from picard.adapters.captivate_fm_note_adapter import CaptivateFmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CAPTIVATE_FM_TOKEN"),
    reason="CAPTIVATE_FM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CAPTIVATE_FM_TOKEN"), reason="CAPTIVATE_FM_TOKEN not set")


def test_captivate_fm_note_round_trip():
    async def _run():
        a = CaptivateFmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "captivate-fm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CAPTIVATE_FM_TOKEN"), reason="CAPTIVATE_FM_TOKEN not set")


def test_captivate_fm_note_health():
    async def _run():
        a = CaptivateFmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
