import asyncio, os
import pytest
from picard.adapters.lodgify_note_adapter import LodgifyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LODGIFY_TOKEN"),
    reason="LODGIFY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LODGIFY_TOKEN"), reason="LODGIFY_TOKEN not set")

def test_lodgify_note_round_trip():
    async def _run():
        a = LodgifyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lodgify-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LODGIFY_TOKEN"), reason="LODGIFY_TOKEN not set")

def test_lodgify_note_health():
    async def _run():
        a = LodgifyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
