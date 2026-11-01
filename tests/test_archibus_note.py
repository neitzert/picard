import asyncio, os
import pytest
from picard.adapters.archibus_note_adapter import ArchibusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ARCHIBUS_TOKEN"),
    reason="ARCHIBUS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ARCHIBUS_TOKEN"), reason="ARCHIBUS_TOKEN not set")

def test_archibus_note_round_trip():
    async def _run():
        a = ArchibusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "archibus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ARCHIBUS_TOKEN"), reason="ARCHIBUS_TOKEN not set")

def test_archibus_note_health():
    async def _run():
        a = ArchibusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
