import asyncio, os
import pytest
from picard.adapters.sapio_note_adapter import SapioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAPIO_TOKEN"),
    reason="SAPIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SAPIO_TOKEN"), reason="SAPIO_TOKEN not set")

def test_sapio_note_round_trip():
    async def _run():
        a = SapioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sapio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SAPIO_TOKEN"), reason="SAPIO_TOKEN not set")

def test_sapio_note_health():
    async def _run():
        a = SapioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
