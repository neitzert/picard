import asyncio, os
import pytest
from picard.adapters.gcp_cloud_tasks_note_adapter import GcpCloudTasksNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_CLOUD_TASKS_TOKEN"),
    reason="GCP_CLOUD_TASKS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GCP_CLOUD_TASKS_TOKEN"), reason="GCP_CLOUD_TASKS_TOKEN not set")


def test_gcp_cloud_tasks_note_round_trip():
    async def _run():
        a = GcpCloudTasksNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-cloud-tasks-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GCP_CLOUD_TASKS_TOKEN"), reason="GCP_CLOUD_TASKS_TOKEN not set")


def test_gcp_cloud_tasks_note_health():
    async def _run():
        a = GcpCloudTasksNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
