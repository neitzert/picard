import asyncio, os
import pytest
from picard.adapters.smtp_mime_note_adapter import SmtpMimeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SMTP_HOST"),
    reason="SMTP_HOST not set",
)



@pytest.mark.skipif(not os.getenv("SMTP_MIME_TOKEN"), reason="SMTP_MIME_TOKEN not set")


def test_smtp_mime_note_round_trip():
    async def _run():
        a = SmtpMimeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "smtp-mime-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SMTP_MIME_TOKEN"), reason="SMTP_MIME_TOKEN not set")


def test_smtp_mime_note_health():
    async def _run():
        a = SmtpMimeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
