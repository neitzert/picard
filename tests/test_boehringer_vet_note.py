import asyncio, os
import pytest
from picard.adapters.boehringer_vet_note_adapter import BoehringerVetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BOEHRINGER_VET_TOKEN"),
    reason="BOEHRINGER_VET_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BOEHRINGER_VET_TOKEN"), reason="BOEHRINGER_VET_TOKEN not set")

def test_boehringer_vet_note_round_trip():
    async def _run():
        a = BoehringerVetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "boehringer-vet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BOEHRINGER_VET_TOKEN"), reason="BOEHRINGER_VET_TOKEN not set")

def test_boehringer_vet_note_health():
    async def _run():
        a = BoehringerVetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
