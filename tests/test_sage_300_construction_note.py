import asyncio, os
import pytest
from picard.adapters.sage_300_construction_note_adapter import Sage300ConstructionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAGE_300_CONSTRUCTION_TOKEN"),
    reason="SAGE_300_CONSTRUCTION_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SAGE_300_CONSTRUCTION_TOKEN"), reason="SAGE_300_CONSTRUCTION_TOKEN not set")


def test_sage_300_construction_note_round_trip():
    async def _run():
        a = Sage300ConstructionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sage-300-construction-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SAGE_300_CONSTRUCTION_TOKEN"), reason="SAGE_300_CONSTRUCTION_TOKEN not set")


def test_sage_300_construction_note_health():
    async def _run():
        a = Sage300ConstructionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
