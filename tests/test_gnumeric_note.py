import asyncio, os
import pytest
from picard.adapters.gnumeric_note_adapter import GnumericNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GNUMERIC_TOKEN"),
    reason="GNUMERIC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GNUMERIC_TOKEN"), reason="GNUMERIC_TOKEN not set")


def test_gnumeric_note_round_trip():
    async def _run():
        a = GnumericNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gnumeric-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GNUMERIC_TOKEN"), reason="GNUMERIC_TOKEN not set")


def test_gnumeric_note_health():
    async def _run():
        a = GnumericNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
