import asyncio, os
import pytest
from picard.adapters.j1939_note_adapter import J1939NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("J1939_TOKEN"),
    reason="J1939_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("J1939_TOKEN"), reason="J1939_TOKEN not set")


def test_j1939_note_round_trip():
    async def _run():
        a = J1939NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "j1939-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("J1939_TOKEN"), reason="J1939_TOKEN not set")


def test_j1939_note_health():
    async def _run():
        a = J1939NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
