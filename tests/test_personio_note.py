import asyncio, os
import pytest
from picard.adapters.personio_note_adapter import PersonioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PERSONIO_TOKEN"),
    reason="PERSONIO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PERSONIO_TOKEN"), reason="PERSONIO_TOKEN not set")

def test_personio_note_round_trip():
    async def _run():
        a = PersonioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "personio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PERSONIO_TOKEN"), reason="PERSONIO_TOKEN not set")

def test_personio_note_health():
    async def _run():
        a = PersonioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
