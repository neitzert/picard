import asyncio, os
import pytest
from picard.adapters.buffer_note_adapter import BufferNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BUFFER_TOKEN"),
    reason="BUFFER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BUFFER_TOKEN"), reason="BUFFER_TOKEN not set")


def test_buffer_note_round_trip():
    async def _run():
        a = BufferNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "buffer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BUFFER_TOKEN"), reason="BUFFER_TOKEN not set")


def test_buffer_note_health():
    async def _run():
        a = BufferNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
