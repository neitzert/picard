import asyncio, os
import pytest
from picard.adapters.o9_solutions_note_adapter import O9SolutionsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("O9_SOLUTIONS_TOKEN"),
    reason="O9_SOLUTIONS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("O9_SOLUTIONS_TOKEN"), reason="O9_SOLUTIONS_TOKEN not set")


def test_o9_solutions_note_round_trip():
    async def _run():
        a = O9SolutionsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "o9-solutions-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("O9_SOLUTIONS_TOKEN"), reason="O9_SOLUTIONS_TOKEN not set")


def test_o9_solutions_note_health():
    async def _run():
        a = O9SolutionsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
