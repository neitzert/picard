import asyncio, os
import pytest
from picard.adapters.sap_sd_note_adapter import SapSdNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAP_SD_TOKEN"),
    reason="SAP_SD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SAP_SD_TOKEN"), reason="SAP_SD_TOKEN not set")

def test_sap_sd_note_round_trip():
    async def _run():
        a = SapSdNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sap-sd-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SAP_SD_TOKEN"), reason="SAP_SD_TOKEN not set")

def test_sap_sd_note_health():
    async def _run():
        a = SapSdNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
