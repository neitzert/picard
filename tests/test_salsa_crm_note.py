import asyncio, os
import pytest
from picard.adapters.salsa_crm_note_adapter import SalsaCrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SALSA_CRM_TOKEN"),
    reason="SALSA_CRM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SALSA_CRM_TOKEN"), reason="SALSA_CRM_TOKEN not set")


def test_salsa_crm_note_round_trip():
    async def _run():
        a = SalsaCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "salsa-crm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SALSA_CRM_TOKEN"), reason="SALSA_CRM_TOKEN not set")


def test_salsa_crm_note_health():
    async def _run():
        a = SalsaCrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
