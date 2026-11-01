import asyncio, os
import pytest
from picard.adapters.hivemq_note_adapter import HivemqNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HIVE_HOST"),
    reason="HIVE_HOST not set",
)



@pytest.mark.skipif(not os.getenv("HIVEMQ_TOKEN"), reason="HIVEMQ_TOKEN not set")


def test_hivemq_note_round_trip():
    async def _run():
        a = HivemqNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hivemq-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HIVEMQ_TOKEN"), reason="HIVEMQ_TOKEN not set")


def test_hivemq_note_health():
    async def _run():
        a = HivemqNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
