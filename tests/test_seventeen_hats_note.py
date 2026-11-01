import asyncio, os
import pytest
from picard.adapters.seventeen_hats_note_adapter import SeventeenHatsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SEVENTEEN_HATS_TOKEN"),
    reason="SEVENTEEN_HATS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SEVENTEEN_HATS_TOKEN"), reason="SEVENTEEN_HATS_TOKEN not set")


def test_seventeen_hats_note_round_trip():
    async def _run():
        a = SeventeenHatsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "seventeen-hats-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SEVENTEEN_HATS_TOKEN"), reason="SEVENTEEN_HATS_TOKEN not set")


def test_seventeen_hats_note_health():
    async def _run():
        a = SeventeenHatsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
