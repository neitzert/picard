import asyncio, os
import pytest
from picard.adapters.ams360_note_adapter import Ams360NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AMS360_TOKEN"),
    reason="AMS360_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AMS360_TOKEN"), reason="AMS360_TOKEN not set")


def test_ams360_note_round_trip():
    async def _run():
        a = Ams360NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ams360-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AMS360_TOKEN"), reason="AMS360_TOKEN not set")


def test_ams360_note_health():
    async def _run():
        a = Ams360NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
