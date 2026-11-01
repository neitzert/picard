import asyncio, os
import pytest
from picard.adapters.proc_environ_note_adapter import ProcEnvironNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROC_ENVIRON_TOKEN"),
    reason="PROC_ENVIRON_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PROC_ENVIRON_TOKEN"), reason="PROC_ENVIRON_TOKEN not set")

def test_proc_environ_note_round_trip():
    async def _run():
        a = ProcEnvironNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "proc-environ-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PROC_ENVIRON_TOKEN"), reason="PROC_ENVIRON_TOKEN not set")

def test_proc_environ_note_health():
    async def _run():
        a = ProcEnvironNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
