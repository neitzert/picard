import asyncio, os
import pytest
from picard.adapters.job_nimbus_note_adapter import JobNimbusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JOB_NIMBUS_TOKEN"),
    reason="JOB_NIMBUS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("JOB_NIMBUS_TOKEN"), reason="JOB_NIMBUS_TOKEN not set")

def test_job_nimbus_note_round_trip():
    async def _run():
        a = JobNimbusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "job-nimbus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("JOB_NIMBUS_TOKEN"), reason="JOB_NIMBUS_TOKEN not set")

def test_job_nimbus_note_health():
    async def _run():
        a = JobNimbusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
