import asyncio, os
import pytest
from picard.adapters.manhattan_associates_note_adapter import ManhattanAssociatesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MANHATTAN_ASSOCIATES_TOKEN"),
    reason="MANHATTAN_ASSOCIATES_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MANHATTAN_ASSOCIATES_TOKEN"), reason="MANHATTAN_ASSOCIATES_TOKEN not set")


def test_manhattan_associates_note_round_trip():
    async def _run():
        a = ManhattanAssociatesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "manhattan-associates-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MANHATTAN_ASSOCIATES_TOKEN"), reason="MANHATTAN_ASSOCIATES_TOKEN not set")


def test_manhattan_associates_note_health():
    async def _run():
        a = ManhattanAssociatesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
