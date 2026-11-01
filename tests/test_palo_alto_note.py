import asyncio, os
import pytest
from picard.adapters.palo_alto_note_adapter import PaloAltoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PALO_ALTO_TOKEN"),
    reason="PALO_ALTO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PALO_ALTO_TOKEN"), reason="PALO_ALTO_TOKEN not set")


def test_palo_alto_note_round_trip():
    async def _run():
        a = PaloAltoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "palo-alto-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PALO_ALTO_TOKEN"), reason="PALO_ALTO_TOKEN not set")


def test_palo_alto_note_health():
    async def _run():
        a = PaloAltoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
