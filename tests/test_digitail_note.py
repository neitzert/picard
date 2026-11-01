import asyncio, os
import pytest
from picard.adapters.digitail_note_adapter import DigitailNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DIGITAIL_TOKEN"),
    reason="DIGITAIL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DIGITAIL_TOKEN"), reason="DIGITAIL_TOKEN not set")


def test_digitail_note_round_trip():
    async def _run():
        a = DigitailNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "digitail-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DIGITAIL_TOKEN"), reason="DIGITAIL_TOKEN not set")


def test_digitail_note_health():
    async def _run():
        a = DigitailNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
