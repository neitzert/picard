import asyncio, os
import pytest
from picard.adapters.vcalendar_note_adapter import VcalendarNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VCALENDAR_TOKEN"),
    reason="VCALENDAR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VCALENDAR_TOKEN"), reason="VCALENDAR_TOKEN not set")


def test_vcalendar_note_round_trip():
    async def _run():
        a = VcalendarNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "vcalendar-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VCALENDAR_TOKEN"), reason="VCALENDAR_TOKEN not set")


def test_vcalendar_note_health():
    async def _run():
        a = VcalendarNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
