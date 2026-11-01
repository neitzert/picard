import asyncio, os
import pytest
from picard.adapters.procore_note_adapter import ProcoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROCORE_TOKEN"),
    reason="PROCORE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PROCORE_TOKEN"), reason="PROCORE_TOKEN not set")

def test_procore_note_round_trip():
    async def _run():
        a = ProcoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "procore-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PROCORE_TOKEN"), reason="PROCORE_TOKEN not set")

def test_procore_note_health():
    async def _run():
        a = ProcoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
