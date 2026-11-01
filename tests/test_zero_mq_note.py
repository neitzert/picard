import asyncio, os
import pytest
from picard.adapters.zero_mq_note_adapter import ZeroMqNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZERO_MQ_TOKEN"),
    reason="ZERO_MQ_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZERO_MQ_TOKEN"), reason="ZERO_MQ_TOKEN not set")


def test_zero_mq_note_round_trip():
    async def _run():
        a = ZeroMqNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zero-mq-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZERO_MQ_TOKEN"), reason="ZERO_MQ_TOKEN not set")


def test_zero_mq_note_health():
    async def _run():
        a = ZeroMqNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
