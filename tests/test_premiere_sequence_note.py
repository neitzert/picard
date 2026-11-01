import asyncio, os
import pytest
from picard.adapters.premiere_sequence_note_adapter import PremiereSequenceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PREMIERE_SEQUENCE_TOKEN"),
    reason="PREMIERE_SEQUENCE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PREMIERE_SEQUENCE_TOKEN"), reason="PREMIERE_SEQUENCE_TOKEN not set")

def test_premiere_sequence_note_round_trip():
    async def _run():
        a = PremiereSequenceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "premiere-sequence-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PREMIERE_SEQUENCE_TOKEN"), reason="PREMIERE_SEQUENCE_TOKEN not set")

def test_premiere_sequence_note_health():
    async def _run():
        a = PremiereSequenceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
