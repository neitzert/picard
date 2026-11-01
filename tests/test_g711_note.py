import asyncio, os
import pytest
from picard.adapters.g711_note_adapter import G711NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("G711_TOKEN"),
    reason="G711_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("G711_TOKEN"), reason="G711_TOKEN not set")


def test_g711_note_round_trip():
    async def _run():
        a = G711NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "g711-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("G711_TOKEN"), reason="G711_TOKEN not set")


def test_g711_note_health():
    async def _run():
        a = G711NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
