import asyncio, os
import pytest
from picard.adapters.iscsi_note_adapter import IscsiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ISCSI_HOST"),
    reason="ISCSI_HOST not set",
)


@pytest.mark.skipif(not os.getenv("ISCSI_TOKEN"), reason="ISCSI_TOKEN not set")

def test_iscsi_note_round_trip():
    async def _run():
        a = IscsiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "iscsi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ISCSI_TOKEN"), reason="ISCSI_TOKEN not set")

def test_iscsi_note_health():
    async def _run():
        a = IscsiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
