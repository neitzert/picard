import asyncio, os
import pytest
from picard.adapters.pcap_comment_note_adapter import PcapCommentNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PCAP_COMMENT_NOTE_API_TOKEN"),
    reason="PCAP_COMMENT_NOTE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PCAP_COMMENT_NOTE_API_TOKEN"), reason="PCAP_COMMENT_NOTE_API_TOKEN not set")

def test_pcap_comment_note_round_trip():
    async def _run():
        a = PcapCommentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pcap-comment-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PCAP_COMMENT_NOTE_API_TOKEN"), reason="PCAP_COMMENT_NOTE_API_TOKEN not set")

def test_pcap_comment_note_health():
    async def _run():
        a = PcapCommentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
