import asyncio, os
import pytest
from picard.adapters.dalet_note_adapter import DaletNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DALET_TOKEN"),
    reason="DALET_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DALET_TOKEN"), reason="DALET_TOKEN not set")

def test_dalet_note_round_trip():
    async def _run():
        a = DaletNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dalet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DALET_TOKEN"), reason="DALET_TOKEN not set")

def test_dalet_note_health():
    async def _run():
        a = DaletNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
