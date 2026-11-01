import asyncio, os
import pytest
from picard.adapters.mailercloud_note_adapter import MailercloudNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MAILERCLOUD_TOKEN"),
    reason="MAILERCLOUD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MAILERCLOUD_TOKEN"), reason="MAILERCLOUD_TOKEN not set")


def test_mailercloud_note_round_trip():
    async def _run():
        a = MailercloudNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mailercloud-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MAILERCLOUD_TOKEN"), reason="MAILERCLOUD_TOKEN not set")


def test_mailercloud_note_health():
    async def _run():
        a = MailercloudNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
