import asyncio, os
import pytest
from picard.adapters.topdesk_note_adapter import TopdeskNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOPDESK_TOKEN"),
    reason="TOPDESK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TOPDESK_TOKEN"), reason="TOPDESK_TOKEN not set")


def test_topdesk_note_round_trip():
    async def _run():
        a = TopdeskNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "topdesk-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TOPDESK_TOKEN"), reason="TOPDESK_TOKEN not set")


def test_topdesk_note_health():
    async def _run():
        a = TopdeskNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
