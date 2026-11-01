import asyncio, os
import pytest
from picard.adapters.pallyy_note_adapter import PallyyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PALLYY_TOKEN"),
    reason="PALLYY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PALLYY_TOKEN"), reason="PALLYY_TOKEN not set")


def test_pallyy_note_round_trip():
    async def _run():
        a = PallyyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pallyy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PALLYY_TOKEN"), reason="PALLYY_TOKEN not set")


def test_pallyy_note_health():
    async def _run():
        a = PallyyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
