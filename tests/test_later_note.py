import asyncio, os
import pytest
from picard.adapters.later_note_adapter import LaterNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LATER_TOKEN"),
    reason="LATER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LATER_TOKEN"), reason="LATER_TOKEN not set")


def test_later_note_round_trip():
    async def _run():
        a = LaterNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "later-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LATER_TOKEN"), reason="LATER_TOKEN not set")


def test_later_note_health():
    async def _run():
        a = LaterNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
