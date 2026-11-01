import asyncio, os
import pytest
from picard.adapters.freestyle_solutions_note_adapter import FreestyleSolutionsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FREESTYLE_SOLUTIONS_TOKEN"),
    reason="FREESTYLE_SOLUTIONS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FREESTYLE_SOLUTIONS_TOKEN"), reason="FREESTYLE_SOLUTIONS_TOKEN not set")


def test_freestyle_solutions_note_round_trip():
    async def _run():
        a = FreestyleSolutionsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "freestyle-solutions-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FREESTYLE_SOLUTIONS_TOKEN"), reason="FREESTYLE_SOLUTIONS_TOKEN not set")


def test_freestyle_solutions_note_health():
    async def _run():
        a = FreestyleSolutionsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
