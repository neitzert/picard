import asyncio, os
import pytest
from picard.adapters.pipe17_note_adapter import Pipe17NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIPE17_TOKEN"),
    reason="PIPE17_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PIPE17_TOKEN"), reason="PIPE17_TOKEN not set")


def test_pipe17_note_round_trip():
    async def _run():
        a = Pipe17NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pipe17-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PIPE17_TOKEN"), reason="PIPE17_TOKEN not set")


def test_pipe17_note_health():
    async def _run():
        a = Pipe17NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
