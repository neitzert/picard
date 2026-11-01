import asyncio, os
import pytest
from picard.adapters.f5_note_adapter import F5NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("F5_TOKEN"),
    reason="F5_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("F5_TOKEN"), reason="F5_TOKEN not set")


def test_f5_note_round_trip():
    async def _run():
        a = F5NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "f5-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("F5_TOKEN"), reason="F5_TOKEN not set")


def test_f5_note_health():
    async def _run():
        a = F5NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
