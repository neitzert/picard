import asyncio, os
import pytest
from picard.adapters.datagrip_note_adapter import DatagripNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DATAGRIP_TOKEN"),
    reason="DATAGRIP_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DATAGRIP_TOKEN"), reason="DATAGRIP_TOKEN not set")

def test_datagrip_note_round_trip():
    async def _run():
        a = DatagripNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "datagrip-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DATAGRIP_TOKEN"), reason="DATAGRIP_TOKEN not set")

def test_datagrip_note_health():
    async def _run():
        a = DatagripNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
