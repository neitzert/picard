import asyncio, os
import pytest
from picard.adapters.sap_co_note_adapter import SapCoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SAP_CO_TOKEN"),
    reason="SAP_CO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SAP_CO_TOKEN"), reason="SAP_CO_TOKEN not set")

def test_sap_co_note_round_trip():
    async def _run():
        a = SapCoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sap-co-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SAP_CO_TOKEN"), reason="SAP_CO_TOKEN not set")

def test_sap_co_note_health():
    async def _run():
        a = SapCoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
