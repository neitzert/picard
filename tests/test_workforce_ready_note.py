import asyncio, os
import pytest
from picard.adapters.workforce_ready_note_adapter import WorkforceReadyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WORKFORCE_READY_TOKEN"),
    reason="WORKFORCE_READY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WORKFORCE_READY_TOKEN"), reason="WORKFORCE_READY_TOKEN not set")

def test_workforce_ready_note_round_trip():
    async def _run():
        a = WorkforceReadyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "workforce-ready-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WORKFORCE_READY_TOKEN"), reason="WORKFORCE_READY_TOKEN not set")

def test_workforce_ready_note_health():
    async def _run():
        a = WorkforceReadyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
