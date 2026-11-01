import asyncio, os
import pytest
from picard.adapters.rover_pet_note_adapter import RoverPetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ROVER_PET_TOKEN"),
    reason="ROVER_PET_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ROVER_PET_TOKEN"), reason="ROVER_PET_TOKEN not set")


def test_rover_pet_note_round_trip():
    async def _run():
        a = RoverPetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "rover-pet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ROVER_PET_TOKEN"), reason="ROVER_PET_TOKEN not set")


def test_rover_pet_note_health():
    async def _run():
        a = RoverPetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
