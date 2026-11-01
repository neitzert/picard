import asyncio, os
import pytest
from picard.adapters.github_pr_note_adapter import GithubPrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GITHUB_PR_TOKEN"),
    reason="GITHUB_PR_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GITHUB_PR_TOKEN"), reason="GITHUB_PR_TOKEN not set")


def test_github_pr_note_round_trip():
    async def _run():
        a = GithubPrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "github-pr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GITHUB_PR_TOKEN"), reason="GITHUB_PR_TOKEN not set")


def test_github_pr_note_health():
    async def _run():
        a = GithubPrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
