import asyncio, os
import pytest
from picard.adapters.marq_note_adapter import MarqNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MARQ_TOKEN"),
    reason="MARQ_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MARQ_TOKEN"), reason="MARQ_TOKEN not set")


def test_marq_note_round_trip():
    async def _run():
        a = MarqNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "marq-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MARQ_TOKEN"), reason="MARQ_TOKEN not set")


def test_marq_note_health():
    async def _run():
        a = MarqNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
