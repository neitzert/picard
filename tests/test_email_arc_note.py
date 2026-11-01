import asyncio, os
import pytest
from picard.adapters.email_arc_note_adapter import EmailArcNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("EMAIL_ARC_TOKEN"),
    reason="EMAIL_ARC_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("EMAIL_ARC_TOKEN"), reason="EMAIL_ARC_TOKEN not set")


def test_email_arc_note_round_trip():
    async def _run():
        a = EmailArcNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "email-arc-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("EMAIL_ARC_TOKEN"), reason="EMAIL_ARC_TOKEN not set")


def test_email_arc_note_health():
    async def _run():
        a = EmailArcNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
