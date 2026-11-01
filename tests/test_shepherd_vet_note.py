import asyncio, os
import pytest
from picard.adapters.shepherd_vet_note_adapter import ShepherdVetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHEPHERD_VET_TOKEN"),
    reason="SHEPHERD_VET_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHEPHERD_VET_TOKEN"), reason="SHEPHERD_VET_TOKEN not set")


def test_shepherd_vet_note_round_trip():
    async def _run():
        a = ShepherdVetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shepherd-vet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHEPHERD_VET_TOKEN"), reason="SHEPHERD_VET_TOKEN not set")


def test_shepherd_vet_note_health():
    async def _run():
        a = ShepherdVetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
