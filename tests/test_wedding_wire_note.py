import asyncio, os
import pytest
from picard.adapters.wedding_wire_note_adapter import WeddingWireNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WEDDING_WIRE_TOKEN"),
    reason="WEDDING_WIRE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WEDDING_WIRE_TOKEN"), reason="WEDDING_WIRE_TOKEN not set")


def test_wedding_wire_note_round_trip():
    async def _run():
        a = WeddingWireNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wedding-wire-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WEDDING_WIRE_TOKEN"), reason="WEDDING_WIRE_TOKEN not set")


def test_wedding_wire_note_health():
    async def _run():
        a = WeddingWireNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
