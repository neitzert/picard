import asyncio, os
import pytest
from picard.adapters.accelevents_note_adapter import AcceleventsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ACCELEVENTS_TOKEN"),
    reason="ACCELEVENTS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ACCELEVENTS_TOKEN"), reason="ACCELEVENTS_TOKEN not set")

def test_accelevents_note_round_trip():
    async def _run():
        a = AcceleventsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "accelevents-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ACCELEVENTS_TOKEN"), reason="ACCELEVENTS_TOKEN not set")

def test_accelevents_note_health():
    async def _run():
        a = AcceleventsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
