import asyncio, os
import pytest
from picard.adapters.aircall_note_adapter import AircallNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IRC_SERVER"),
    reason="IRC_SERVER not set",
)


@pytest.mark.skipif(not os.getenv("AIRCALL_TOKEN"), reason="AIRCALL_TOKEN not set")

def test_aircall_note_round_trip():
    async def _run():
        a = AircallNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aircall-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AIRCALL_TOKEN"), reason="AIRCALL_TOKEN not set")

def test_aircall_note_health():
    async def _run():
        a = AircallNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
