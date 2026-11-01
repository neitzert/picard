import asyncio, os
import pytest
from picard.adapters.github_gist_note_adapter import GithubGistNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GITHUB_GIST_TOKEN"),
    reason="GITHUB_GIST_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GITHUB_GIST_TOKEN"), reason="GITHUB_GIST_TOKEN not set")


def test_github_gist_note_round_trip():
    async def _run():
        a = GithubGistNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "github-gist-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GITHUB_GIST_TOKEN"), reason="GITHUB_GIST_TOKEN not set")


def test_github_gist_note_health():
    async def _run():
        a = GithubGistNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
