import asyncio, os
import pytest
from picard.adapters.labx_note_adapter import LabxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LABX_TOKEN"),
    reason="LABX_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LABX_TOKEN"), reason="LABX_TOKEN not set")

def test_labx_note_round_trip():
    async def _run():
        a = LabxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "labx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LABX_TOKEN"), reason="LABX_TOKEN not set")

def test_labx_note_health():
    async def _run():
        a = LabxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
