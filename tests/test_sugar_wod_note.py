import asyncio, os
import pytest
from picard.adapters.sugar_wod_note_adapter import SugarWodNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SUGAR_WOD_TOKEN"),
    reason="SUGAR_WOD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SUGAR_WOD_TOKEN"), reason="SUGAR_WOD_TOKEN not set")


def test_sugar_wod_note_round_trip():
    async def _run():
        a = SugarWodNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sugar-wod-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SUGAR_WOD_TOKEN"), reason="SUGAR_WOD_TOKEN not set")


def test_sugar_wod_note_health():
    async def _run():
        a = SugarWodNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
