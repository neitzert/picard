import asyncio, os
import pytest
from picard.adapters.protobuf_comment_note_adapter import ProtobufCommentNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROTOBUF_COMMENT_NOTE_API_TOKEN"),
    reason="PROTOBUF_COMMENT_NOTE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PROTOBUF_COMMENT_NOTE_API_TOKEN"), reason="PROTOBUF_COMMENT_NOTE_API_TOKEN not set")

def test_protobuf_comment_note_round_trip():
    async def _run():
        a = ProtobufCommentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "protobuf-comment-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PROTOBUF_COMMENT_NOTE_API_TOKEN"), reason="PROTOBUF_COMMENT_NOTE_API_TOKEN not set")

def test_protobuf_comment_note_health():
    async def _run():
        a = ProtobufCommentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
