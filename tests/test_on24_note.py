import asyncio, os
import pytest
from picard.adapters.on24_note_adapter import On24NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ON24_TOKEN"),
    reason="ON24_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ON24_TOKEN"), reason="ON24_TOKEN not set")

def test_on24_note_round_trip():
    async def _run():
        a = On24NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "on24-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ON24_TOKEN"), reason="ON24_TOKEN not set")

def test_on24_note_health():
    async def _run():
        a = On24NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
