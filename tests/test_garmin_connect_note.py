import asyncio, os
import pytest
from picard.adapters.garmin_connect_note_adapter import GarminConnectNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GARMIN_CONNECT_TOKEN"),
    reason="GARMIN_CONNECT_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GARMIN_CONNECT_TOKEN"), reason="GARMIN_CONNECT_TOKEN not set")

def test_garmin_connect_note_round_trip():
    async def _run():
        a = GarminConnectNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "garmin-connect-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GARMIN_CONNECT_TOKEN"), reason="GARMIN_CONNECT_TOKEN not set")

def test_garmin_connect_note_health():
    async def _run():
        a = GarminConnectNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
