import asyncio, os
import pytest
from picard.adapters.ok_ru_note_adapter import OkRuNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OK_RU_TOKEN"),
    reason="OK_RU_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OK_RU_TOKEN"), reason="OK_RU_TOKEN not set")


def test_ok_ru_note_round_trip():
    async def _run():
        a = OkRuNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ok-ru-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OK_RU_TOKEN"), reason="OK_RU_TOKEN not set")


def test_ok_ru_note_health():
    async def _run():
        a = OkRuNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
