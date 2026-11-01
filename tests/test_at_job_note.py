import asyncio, os
import pytest
from picard.adapters.at_job_note_adapter import AtJobNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AT_JOB_TOKEN"),
    reason="AT_JOB_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AT_JOB_TOKEN"), reason="AT_JOB_TOKEN not set")

def test_at_job_note_round_trip():
    async def _run():
        a = AtJobNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "at-job-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AT_JOB_TOKEN"), reason="AT_JOB_TOKEN not set")

def test_at_job_note_health():
    async def _run():
        a = AtJobNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
