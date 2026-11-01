import asyncio, os
import pytest
from picard.adapters.edius_note_adapter import EdiusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EDIUS_TOKEN"),
    reason="EDIUS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EDIUS_TOKEN"), reason="EDIUS_TOKEN not set")


def test_edius_note_round_trip():
    async def _run():
        a = EdiusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "edius-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EDIUS_TOKEN"), reason="EDIUS_TOKEN not set")


def test_edius_note_health():
    async def _run():
        a = EdiusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
