import asyncio, os
import pytest
from picard.adapters.email_dmarc_note_adapter import EmailDmarcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EMAIL_DMARC_TOKEN"),
    reason="EMAIL_DMARC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EMAIL_DMARC_TOKEN"), reason="EMAIL_DMARC_TOKEN not set")


def test_email_dmarc_note_round_trip():
    async def _run():
        a = EmailDmarcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "email-dmarc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EMAIL_DMARC_TOKEN"), reason="EMAIL_DMARC_TOKEN not set")


def test_email_dmarc_note_health():
    async def _run():
        a = EmailDmarcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
