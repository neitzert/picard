import asyncio, os
import pytest
from picard.adapters.gcp_dialogflow_note_adapter import GcpDialogflowNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GCP_DIALOGFLOW_TOKEN"),
    reason="GCP_DIALOGFLOW_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GCP_DIALOGFLOW_TOKEN"), reason="GCP_DIALOGFLOW_TOKEN not set")

def test_gcp_dialogflow_note_round_trip():
    async def _run():
        a = GcpDialogflowNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gcp-dialogflow-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GCP_DIALOGFLOW_TOKEN"), reason="GCP_DIALOGFLOW_TOKEN not set")

def test_gcp_dialogflow_note_health():
    async def _run():
        a = GcpDialogflowNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
