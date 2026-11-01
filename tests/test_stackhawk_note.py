import asyncio, os
import pytest
from picard.adapters.stackhawk_note_adapter import StackhawkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STACKHAWK_TOKEN"),
    reason="STACKHAWK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("STACKHAWK_TOKEN"), reason="STACKHAWK_TOKEN not set")

def test_stackhawk_note_round_trip():
    async def _run():
        a = StackhawkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "stackhawk-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("STACKHAWK_TOKEN"), reason="STACKHAWK_TOKEN not set")

def test_stackhawk_note_health():
    async def _run():
        a = StackhawkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
