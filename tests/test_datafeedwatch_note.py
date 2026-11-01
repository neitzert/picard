import asyncio, os
import pytest
from picard.adapters.datafeedwatch_note_adapter import DatafeedwatchNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DATAFEEDWATCH_TOKEN"),
    reason="DATAFEEDWATCH_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DATAFEEDWATCH_TOKEN"), reason="DATAFEEDWATCH_TOKEN not set")


def test_datafeedwatch_note_round_trip():
    async def _run():
        a = DatafeedwatchNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "datafeedwatch-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DATAFEEDWATCH_TOKEN"), reason="DATAFEEDWATCH_TOKEN not set")


def test_datafeedwatch_note_health():
    async def _run():
        a = DatafeedwatchNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
