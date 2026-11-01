import asyncio, os
import pytest
from picard.adapters.git_tag_note_adapter import GitTagNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GIT_TAG_TOKEN"),
    reason="GIT_TAG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GIT_TAG_TOKEN"), reason="GIT_TAG_TOKEN not set")


def test_git_tag_note_round_trip():
    async def _run():
        a = GitTagNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "git-tag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GIT_TAG_TOKEN"), reason="GIT_TAG_TOKEN not set")


def test_git_tag_note_health():
    async def _run():
        a = GitTagNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
