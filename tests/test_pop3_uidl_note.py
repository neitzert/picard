import asyncio, os
import pytest
from picard.adapters.pop3_uidl_note_adapter import Pop3UidlNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("POP3_HOST"),
    reason="POP3_HOST not set",
)



@pytest.mark.skipif(not os.getenv("POP3_UIDL_TOKEN"), reason="POP3_UIDL_TOKEN not set")


def test_pop3_uidl_note_round_trip():
    async def _run():
        a = Pop3UidlNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pop3-uidl-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("POP3_UIDL_TOKEN"), reason="POP3_UIDL_TOKEN not set")


def test_pop3_uidl_note_health():
    async def _run():
        a = Pop3UidlNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
