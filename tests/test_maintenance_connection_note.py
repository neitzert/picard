import asyncio, os
import pytest
from picard.adapters.maintenance_connection_note_adapter import MaintenanceConnectionNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MAINTENANCE_CONNECTION_TOKEN"),
    reason="MAINTENANCE_CONNECTION_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MAINTENANCE_CONNECTION_TOKEN"), reason="MAINTENANCE_CONNECTION_TOKEN not set")

def test_maintenance_connection_note_round_trip():
    async def _run():
        a = MaintenanceConnectionNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "maintenance-connection-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MAINTENANCE_CONNECTION_TOKEN"), reason="MAINTENANCE_CONNECTION_TOKEN not set")

def test_maintenance_connection_note_health():
    async def _run():
        a = MaintenanceConnectionNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
