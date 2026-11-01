import asyncio, os
import pytest
from picard.adapters.therabill_note_adapter import TherabillNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("THERABILL_TOKEN"),
    reason="THERABILL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("THERABILL_TOKEN"), reason="THERABILL_TOKEN not set")


def test_therabill_note_round_trip():
    async def _run():
        a = TherabillNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "therabill-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("THERABILL_TOKEN"), reason="THERABILL_TOKEN not set")


def test_therabill_note_health():
    async def _run():
        a = TherabillNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
