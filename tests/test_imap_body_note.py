import asyncio, os
import pytest
from picard.adapters.imap_body_note_adapter import ImapBodyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IMAP_HOST"),
    reason="IMAP_HOST not set",
)



@pytest.mark.skipif(not os.getenv("IMAP_BODY_TOKEN"), reason="IMAP_BODY_TOKEN not set")


def test_imap_body_note_round_trip():
    async def _run():
        a = ImapBodyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "imap-body-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("IMAP_BODY_TOKEN"), reason="IMAP_BODY_TOKEN not set")


def test_imap_body_note_health():
    async def _run():
        a = ImapBodyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
