import asyncio, os
import pytest
from picard.adapters.slack_attachment_note_adapter import SlackAttachmentNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SLACK_ATTACHMENT_TOKEN"),
    reason="SLACK_ATTACHMENT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SLACK_ATTACHMENT_TOKEN"), reason="SLACK_ATTACHMENT_TOKEN not set")


def test_slack_attachment_note_round_trip():
    async def _run():
        a = SlackAttachmentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "slack-attachment-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SLACK_ATTACHMENT_TOKEN"), reason="SLACK_ATTACHMENT_TOKEN not set")


def test_slack_attachment_note_health():
    async def _run():
        a = SlackAttachmentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
