import asyncio, os
import pytest
from picard.adapters.incident_io_note_adapter import IncidentIoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INCIDENT_IO_TOKEN"),
    reason="INCIDENT_IO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("INCIDENT_IO_TOKEN"), reason="INCIDENT_IO_TOKEN not set")

def test_incident_io_note_round_trip():
    async def _run():
        a = IncidentIoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "incident-io-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("INCIDENT_IO_TOKEN"), reason="INCIDENT_IO_TOKEN not set")

def test_incident_io_note_health():
    async def _run():
        a = IncidentIoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
