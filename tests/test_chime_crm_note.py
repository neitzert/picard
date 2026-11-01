import asyncio, os
import pytest
from picard.adapters.chime_crm_note_adapter import ChimeCrmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHIME_CRM_TOKEN"),
    reason="CHIME_CRM_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CHIME_CRM_TOKEN"), reason="CHIME_CRM_TOKEN not set")

def test_chime_crm_note_round_trip():
    async def _run():
        a = ChimeCrmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "chime-crm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CHIME_CRM_TOKEN"), reason="CHIME_CRM_TOKEN not set")

def test_chime_crm_note_health():
    async def _run():
        a = ChimeCrmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
