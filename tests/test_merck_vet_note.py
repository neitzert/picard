import asyncio, os
import pytest
from picard.adapters.merck_vet_note_adapter import MerckVetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MERCK_VET_TOKEN"),
    reason="MERCK_VET_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MERCK_VET_TOKEN"), reason="MERCK_VET_TOKEN not set")

def test_merck_vet_note_round_trip():
    async def _run():
        a = MerckVetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "merck-vet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MERCK_VET_TOKEN"), reason="MERCK_VET_TOKEN not set")

def test_merck_vet_note_health():
    async def _run():
        a = MerckVetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
