import asyncio, os
import pytest
from picard.adapters.gcp_iot_core_note_adapter import GcpIotCoreNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_IOT_CORE_TOKEN"),
    reason="GCP_IOT_CORE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GCP_IOT_CORE_TOKEN"), reason="GCP_IOT_CORE_TOKEN not set")


def test_gcp_iot_core_note_round_trip():
    async def _run():
        a = GcpIotCoreNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-iot-core-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GCP_IOT_CORE_TOKEN"), reason="GCP_IOT_CORE_TOKEN not set")


def test_gcp_iot_core_note_health():
    async def _run():
        a = GcpIotCoreNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
