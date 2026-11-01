import asyncio, os
import pytest
from picard.adapters.novatime_note_adapter import NovatimeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NOVATIME_TOKEN"),
    reason="NOVATIME_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NOVATIME_TOKEN"), reason="NOVATIME_TOKEN not set")


def test_novatime_note_round_trip():
    async def _run():
        a = NovatimeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "novatime-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NOVATIME_TOKEN"), reason="NOVATIME_TOKEN not set")


def test_novatime_note_health():
    async def _run():
        a = NovatimeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
