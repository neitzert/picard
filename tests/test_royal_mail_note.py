import asyncio, os
import pytest
from picard.adapters.royal_mail_note_adapter import RoyalMailNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ROYAL_MAIL_TOKEN"),
    reason="ROYAL_MAIL_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("ROYAL_MAIL_TOKEN"), reason="ROYAL_MAIL_TOKEN not set")

def test_royal_mail_note_round_trip():
    async def _run():
        a = RoyalMailNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "royal-mail-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("ROYAL_MAIL_TOKEN"), reason="ROYAL_MAIL_TOKEN not set")

def test_royal_mail_note_health():
    async def _run():
        a = RoyalMailNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
