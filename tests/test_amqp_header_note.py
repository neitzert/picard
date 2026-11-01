import asyncio, os
import pytest
from picard.adapters.amqp_header_note_adapter import AmqpHeaderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AMQP_HEADER_TOKEN"),
    reason="AMQP_HEADER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AMQP_HEADER_TOKEN"), reason="AMQP_HEADER_TOKEN not set")

def test_amqp_header_note_round_trip():
    async def _run():
        a = AmqpHeaderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "amqp-header-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AMQP_HEADER_TOKEN"), reason="AMQP_HEADER_TOKEN not set")

def test_amqp_header_note_health():
    async def _run():
        a = AmqpHeaderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
