import asyncio, os
import pytest
from picard.adapters.day_one_note_adapter import DayOneNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DAY_ONE_TOKEN"),
    reason="DAY_ONE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DAY_ONE_TOKEN"), reason="DAY_ONE_TOKEN not set")


def test_day_one_note_round_trip():
    async def _run():
        a = DayOneNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "day-one-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DAY_ONE_TOKEN"), reason="DAY_ONE_TOKEN not set")


def test_day_one_note_health():
    async def _run():
        a = DayOneNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
