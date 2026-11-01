import asyncio, os
import pytest
from picard.adapters.field_routes_note_adapter import FieldRoutesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIELD_ROUTES_TOKEN"),
    reason="FIELD_ROUTES_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FIELD_ROUTES_TOKEN"), reason="FIELD_ROUTES_TOKEN not set")

def test_field_routes_note_round_trip():
    async def _run():
        a = FieldRoutesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "field-routes-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FIELD_ROUTES_TOKEN"), reason="FIELD_ROUTES_TOKEN not set")

def test_field_routes_note_health():
    async def _run():
        a = FieldRoutesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
