import asyncio, os
import pytest
from picard.adapters.zeromq_note_adapter import ZeromqNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZMQ_HOST"),
    reason="ZMQ_HOST not set",
)


@pytest.mark.skipif(not os.getenv("ZEROMQ_TOKEN"), reason="ZEROMQ_TOKEN not set")

def test_zeromq_note_round_trip():
    async def _run():
        a = ZeromqNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zeromq-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ZEROMQ_TOKEN"), reason="ZEROMQ_TOKEN not set")

def test_zeromq_note_health():
    async def _run():
        a = ZeromqNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
