import asyncio, os
import pytest
from picard.adapters.copper_crm_note_adapter import CopperCrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("COPPER_CRM_TOKEN"),
    reason="COPPER_CRM_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("COPPER_CRM_TOKEN"), reason="COPPER_CRM_TOKEN not set")

def test_copper_crm_note_round_trip():
    async def _run():
        a = CopperCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "copper-crm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("COPPER_CRM_TOKEN"), reason="COPPER_CRM_TOKEN not set")

def test_copper_crm_note_health():
    async def _run():
        a = CopperCrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
