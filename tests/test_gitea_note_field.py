import asyncio, os
import pytest
from picard.adapters.gitea_note_field_adapter import GiteaNoteFieldAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GITEA_FIELD_TOKEN"),
    reason="GITEA_FIELD_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GITEA_FIELD_TOKEN"), reason="GITEA_FIELD_TOKEN not set")


def test_gitea_note_field_round_trip():
    async def _run():
        a = GiteaNoteFieldAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gitea-note-field"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GITEA_FIELD_TOKEN"), reason="GITEA_FIELD_TOKEN not set")


def test_gitea_note_field_health():
    async def _run():
        a = GiteaNoteFieldAdapter()
        assert await a.health_check()
    asyncio.run(_run())
