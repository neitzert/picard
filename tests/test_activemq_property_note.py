import asyncio, os
import pytest
from picard.adapters.activemq_property_note_adapter import ActivemqPropertyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ACTIVEMQ_PROPERTY_TOKEN"),
    reason="ACTIVEMQ_PROPERTY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ACTIVEMQ_PROPERTY_TOKEN"), reason="ACTIVEMQ_PROPERTY_TOKEN not set")

def test_activemq_property_note_round_trip():
    async def _run():
        a = ActivemqPropertyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "activemq-property-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ACTIVEMQ_PROPERTY_TOKEN"), reason="ACTIVEMQ_PROPERTY_TOKEN not set")

def test_activemq_property_note_health():
    async def _run():
        a = ActivemqPropertyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
