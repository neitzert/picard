import asyncio, os
import pytest
from picard.adapters.algorand_note_field_note_adapter import AlgorandNoteFieldNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ALGORAND_FIELD_TOKEN"),
    reason="ALGORAND_FIELD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ALGORAND_FIELD_TOKEN"), reason="ALGORAND_FIELD_TOKEN not set")

def test_algorand_note_field_note_round_trip():
    async def _run():
        a = AlgorandNoteFieldNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "algorand-note-field-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ALGORAND_FIELD_TOKEN"), reason="ALGORAND_FIELD_TOKEN not set")

def test_algorand_note_field_note_health():
    async def _run():
        a = AlgorandNoteFieldNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
