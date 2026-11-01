import asyncio, os
import pytest
from picard.adapters.checkfront_note_adapter import CheckfrontNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHECKFRONT_TOKEN"),
    reason="CHECKFRONT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CHECKFRONT_TOKEN"), reason="CHECKFRONT_TOKEN not set")


def test_checkfront_note_round_trip():
    async def _run():
        a = CheckfrontNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "checkfront-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CHECKFRONT_TOKEN"), reason="CHECKFRONT_TOKEN not set")


def test_checkfront_note_health():
    async def _run():
        a = CheckfrontNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
