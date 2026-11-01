import asyncio, os
import pytest
from picard.adapters.power_diary_note_adapter import PowerDiaryNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("POWER_DIARY_TOKEN"),
    reason="POWER_DIARY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("POWER_DIARY_TOKEN"), reason="POWER_DIARY_TOKEN not set")


def test_power_diary_note_round_trip():
    async def _run():
        a = PowerDiaryNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "power-diary-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("POWER_DIARY_TOKEN"), reason="POWER_DIARY_TOKEN not set")


def test_power_diary_note_health():
    async def _run():
        a = PowerDiaryNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
