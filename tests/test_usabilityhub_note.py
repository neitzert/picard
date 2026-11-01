import asyncio, os
import pytest
from picard.adapters.usabilityhub_note_adapter import UsabilityhubNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("USABILITYHUB_TOKEN"),
    reason="USABILITYHUB_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("USABILITYHUB_TOKEN"), reason="USABILITYHUB_TOKEN not set")

def test_usabilityhub_note_round_trip():
    async def _run():
        a = UsabilityhubNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "usabilityhub-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("USABILITYHUB_TOKEN"), reason="USABILITYHUB_TOKEN not set")

def test_usabilityhub_note_health():
    async def _run():
        a = UsabilityhubNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
