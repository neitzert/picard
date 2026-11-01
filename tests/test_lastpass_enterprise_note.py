import asyncio, os
import pytest
from picard.adapters.lastpass_enterprise_note_adapter import LastpassEnterpriseNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LASTPASS_ENTERPRISE_TOKEN"),
    reason="LASTPASS_ENTERPRISE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LASTPASS_ENTERPRISE_TOKEN"), reason="LASTPASS_ENTERPRISE_TOKEN not set")

def test_lastpass_enterprise_note_round_trip():
    async def _run():
        a = LastpassEnterpriseNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lastpass-enterprise-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LASTPASS_ENTERPRISE_TOKEN"), reason="LASTPASS_ENTERPRISE_TOKEN not set")

def test_lastpass_enterprise_note_health():
    async def _run():
        a = LastpassEnterpriseNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
