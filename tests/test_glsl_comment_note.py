import asyncio, os
import pytest
from picard.adapters.glsl_comment_note_adapter import GlslCommentNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GLSL_COMMENT_NOTE_API_TOKEN"),
    reason="GLSL_COMMENT_NOTE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GLSL_COMMENT_NOTE_API_TOKEN"), reason="GLSL_COMMENT_NOTE_API_TOKEN not set")

def test_glsl_comment_note_round_trip():
    async def _run():
        a = GlslCommentNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "glsl-comment-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GLSL_COMMENT_NOTE_API_TOKEN"), reason="GLSL_COMMENT_NOTE_API_TOKEN not set")

def test_glsl_comment_note_health():
    async def _run():
        a = GlslCommentNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
