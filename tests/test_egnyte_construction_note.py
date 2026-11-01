import asyncio, os
import pytest
from picard.adapters.egnyte_construction_note_adapter import EgnyteConstructionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EGNYTE_CONSTRUCTION_TOKEN"),
    reason="EGNYTE_CONSTRUCTION_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("EGNYTE_CONSTRUCTION_TOKEN"), reason="EGNYTE_CONSTRUCTION_TOKEN not set")

def test_egnyte_construction_note_round_trip():
    async def _run():
        a = EgnyteConstructionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "egnyte-construction-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("EGNYTE_CONSTRUCTION_TOKEN"), reason="EGNYTE_CONSTRUCTION_TOKEN not set")

def test_egnyte_construction_note_health():
    async def _run():
        a = EgnyteConstructionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
