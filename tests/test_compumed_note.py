import asyncio, os
import pytest
from picard.adapters.compumed_note_adapter import CompumedNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COMPUMED_TOKEN"),
    reason="COMPUMED_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("COMPUMED_TOKEN"), reason="COMPUMED_TOKEN not set")


def test_compumed_note_round_trip():
    async def _run():
        a = CompumedNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "compumed-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("COMPUMED_TOKEN"), reason="COMPUMED_TOKEN not set")


def test_compumed_note_health():
    async def _run():
        a = CompumedNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
