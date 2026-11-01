import asyncio, os
import pytest
from picard.adapters.canbus_note_adapter import CanbusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CANBUS_INTERFACE"),
    reason="CANBUS_INTERFACE not set",
)



@pytest.mark.skipif(not os.getenv("CANBUS_TOKEN"), reason="CANBUS_TOKEN not set")


def test_canbus_note_round_trip():
    async def _run():
        a = CanbusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "canbus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CANBUS_TOKEN"), reason="CANBUS_TOKEN not set")


def test_canbus_note_health():
    async def _run():
        a = CanbusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
