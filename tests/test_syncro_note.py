import asyncio, os
import pytest
from picard.adapters.syncro_note_adapter import SyncroNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SYNCRO_TOKEN"),
    reason="SYNCRO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SYNCRO_TOKEN"), reason="SYNCRO_TOKEN not set")

def test_syncro_note_round_trip():
    async def _run():
        a = SyncroNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "syncro-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SYNCRO_TOKEN"), reason="SYNCRO_TOKEN not set")

def test_syncro_note_health():
    async def _run():
        a = SyncroNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
