import asyncio, os
import pytest
from picard.adapters.zigbee_note_adapter import ZigbeeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZIGBEE_SERIAL_PORT"),
    reason="ZIGBEE_SERIAL_PORT not set",
)



@pytest.mark.skipif(not os.getenv("ZIGBEE_TOKEN"), reason="ZIGBEE_TOKEN not set")


def test_zigbee_note_round_trip():
    async def _run():
        a = ZigbeeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zigbee-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZIGBEE_TOKEN"), reason="ZIGBEE_TOKEN not set")


def test_zigbee_note_health():
    async def _run():
        a = ZigbeeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
