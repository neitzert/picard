import asyncio, os
import pytest
from picard.adapters.octopus_note_adapter import OctopusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OCTOPUS_NOTE_API_TOKEN"),
    reason="OCTOPUS_NOTE_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OCTOPUS_NOTE_API_TOKEN"), reason="OCTOPUS_NOTE_API_TOKEN not set")


def test_octopus_note_round_trip():
    async def _run():
        a = OctopusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "octopus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OCTOPUS_NOTE_API_TOKEN"), reason="OCTOPUS_NOTE_API_TOKEN not set")


def test_octopus_note_health():
    async def _run():
        a = OctopusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
