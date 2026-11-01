import asyncio, os
import pytest
from picard.adapters.gitlab_snippet_note_adapter import GitlabSnippetNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("IPP_PRINTER"),
    reason="IPP_PRINTER not set",
)



@pytest.mark.skipif(not os.getenv("GITLAB_SNIPPET_TOKEN"), reason="GITLAB_SNIPPET_TOKEN not set")


def test_gitlab_snippet_note_round_trip():
    async def _run():
        a = GitlabSnippetNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gitlab-snippet-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GITLAB_SNIPPET_TOKEN"), reason="GITLAB_SNIPPET_TOKEN not set")


def test_gitlab_snippet_note_health():
    async def _run():
        a = GitlabSnippetNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
