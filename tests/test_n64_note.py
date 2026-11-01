import asyncio, os
import pytest
from picard.adapters.n64_note_adapter import N64NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("N64_TOKEN"),
    reason="N64_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("N64_TOKEN"), reason="N64_TOKEN not set")


def test_n64_note_round_trip():
    async def _run():
        a = N64NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "n64-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("N64_TOKEN"), reason="N64_TOKEN not set")


def test_n64_note_health():
    async def _run():
        a = N64NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
