import asyncio, os
import pytest
from picard.adapters.gcp_cloud_build_note_adapter import GcpCloudBuildNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_CLOUD_BUILD_TOKEN"),
    reason="GCP_CLOUD_BUILD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_CLOUD_BUILD_TOKEN"), reason="GCP_CLOUD_BUILD_TOKEN not set")

def test_gcp_cloud_build_note_round_trip():
    async def _run():
        a = GcpCloudBuildNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-cloud-build-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_CLOUD_BUILD_TOKEN"), reason="GCP_CLOUD_BUILD_TOKEN not set")

def test_gcp_cloud_build_note_health():
    async def _run():
        a = GcpCloudBuildNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
