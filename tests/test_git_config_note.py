import asyncio, os
import pytest
from picard.adapters.git_config_note_adapter import GitConfigNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GIT_CONFIG_TOKEN"),
    reason="GIT_CONFIG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GIT_CONFIG_TOKEN"), reason="GIT_CONFIG_TOKEN not set")


def test_git_config_note_round_trip():
    async def _run():
        a = GitConfigNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "git-config-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GIT_CONFIG_TOKEN"), reason="GIT_CONFIG_TOKEN not set")


def test_git_config_note_health():
    async def _run():
        a = GitConfigNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
