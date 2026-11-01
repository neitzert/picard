import asyncio, os
import pytest
from picard.adapters.mqtt3_note_adapter import Mqtt3NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MQTT3_TOKEN"),
    reason="MQTT3_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MQTT3_TOKEN"), reason="MQTT3_TOKEN not set")

def test_mqtt3_note_round_trip():
    async def _run():
        a = Mqtt3NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mqtt3-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MQTT3_TOKEN"), reason="MQTT3_TOKEN not set")

def test_mqtt3_note_health():
    async def _run():
        a = Mqtt3NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
