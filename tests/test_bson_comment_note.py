import asyncio, os
import pytest
from picard.adapters.bson_comment_note_adapter import BsonCommentNoteAdapter

@pytest.mark.skipif(not os.getenv("BSON_COMMENT_NOTE_TOKEN"), reason="BSON_COMMENT_NOTE_TOKEN not set")

def test_bson_comment_note_round_trip():
    async def _run():
        a = BsonCommentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bson-comment-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BSON_COMMENT_NOTE_TOKEN"), reason="BSON_COMMENT_NOTE_TOKEN not set")

def test_bson_comment_note_health():
    async def _run():
        a = BsonCommentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
