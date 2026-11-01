import asyncio, os
import pytest
from picard.adapters.disco_note_adapter import DiscoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DISCO_TOKEN"),
    reason="DISCO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DISCO_TOKEN"), reason="DISCO_TOKEN not set")

def test_disco_note_round_trip():
    async def _run():
        a = DiscoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "disco-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DISCO_TOKEN"), reason="DISCO_TOKEN not set")

def test_disco_note_health():
    async def _run():
        a = DiscoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
