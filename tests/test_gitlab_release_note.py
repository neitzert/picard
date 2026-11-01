import asyncio, os
import pytest
from picard.adapters.gitlab_release_note_adapter import GitlabReleaseNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GITLAB_RELEASE_TOKEN"),
    reason="GITLAB_RELEASE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GITLAB_RELEASE_TOKEN"), reason="GITLAB_RELEASE_TOKEN not set")


def test_gitlab_release_note_round_trip():
    async def _run():
        a = GitlabReleaseNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gitlab-release-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GITLAB_RELEASE_TOKEN"), reason="GITLAB_RELEASE_TOKEN not set")


def test_gitlab_release_note_health():
    async def _run():
        a = GitlabReleaseNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
