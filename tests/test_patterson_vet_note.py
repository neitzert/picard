import asyncio, os
import pytest
from picard.adapters.patterson_vet_note_adapter import PattersonVetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PATTERSON_VET_TOKEN"),
    reason="PATTERSON_VET_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PATTERSON_VET_TOKEN"), reason="PATTERSON_VET_TOKEN not set")

def test_patterson_vet_note_round_trip():
    async def _run():
        a = PattersonVetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "patterson-vet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PATTERSON_VET_TOKEN"), reason="PATTERSON_VET_TOKEN not set")

def test_patterson_vet_note_health():
    async def _run():
        a = PattersonVetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
