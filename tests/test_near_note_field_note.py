import asyncio, os
import pytest
from picard.adapters.near_note_field_note_adapter import NearNoteFieldNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEAR_FIELD_TOKEN"),
    reason="NEAR_FIELD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NEAR_FIELD_TOKEN"), reason="NEAR_FIELD_TOKEN not set")

def test_near_note_field_note_round_trip():
    async def _run():
        a = NearNoteFieldNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "near-note-field-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NEAR_FIELD_TOKEN"), reason="NEAR_FIELD_TOKEN not set")

def test_near_note_field_note_health():
    async def _run():
        a = NearNoteFieldNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
