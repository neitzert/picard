import asyncio, os
import pytest
from picard.adapters.servicenow_grc_note_adapter import ServicenowGrcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SERVICENOW_GRC_TOKEN"),
    reason="SERVICENOW_GRC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SERVICENOW_GRC_TOKEN"), reason="SERVICENOW_GRC_TOKEN not set")


def test_servicenow_grc_note_round_trip():
    async def _run():
        a = ServicenowGrcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "servicenow-grc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SERVICENOW_GRC_TOKEN"), reason="SERVICENOW_GRC_TOKEN not set")


def test_servicenow_grc_note_health():
    async def _run():
        a = ServicenowGrcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
