import asyncio, os
import pytest
from picard.adapters.kafka_header_note_adapter import KafkaHeaderNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KAFKA_BOOTSTRAP"),
    reason="KAFKA_BOOTSTRAP not set",
)


@pytest.mark.skipif(not os.getenv("KAFKA_HEADER_TOKEN"), reason="KAFKA_HEADER_TOKEN not set")

def test_kafka_header_note_round_trip():
    async def _run():
        a = KafkaHeaderNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kafka-header-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KAFKA_HEADER_TOKEN"), reason="KAFKA_HEADER_TOKEN not set")

def test_kafka_header_note_health():
    async def _run():
        a = KafkaHeaderNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
