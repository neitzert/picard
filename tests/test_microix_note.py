import asyncio, os
import pytest
from picard.adapters.microix_note_adapter import MicroixNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MICROIX_TOKEN"),
    reason="MICROIX_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MICROIX_TOKEN"), reason="MICROIX_TOKEN not set")

def test_microix_note_round_trip():
    async def _run():
        a = MicroixNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "microix-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MICROIX_TOKEN"), reason="MICROIX_TOKEN not set")

def test_microix_note_health():
    async def _run():
        a = MicroixNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
