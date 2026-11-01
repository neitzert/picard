import asyncio, os
import pytest
from picard.adapters.go_build_tag_note_adapter import GoBuildTagNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GO_BUILD_TAG_TOKEN"),
    reason="GO_BUILD_TAG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("GO_BUILD_TAG_TOKEN"), reason="GO_BUILD_TAG_TOKEN not set")

def test_go_build_tag_note_round_trip():
    async def _run():
        a = GoBuildTagNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "go-build-tag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("GO_BUILD_TAG_TOKEN"), reason="GO_BUILD_TAG_TOKEN not set")

def test_go_build_tag_note_health():
    async def _run():
        a = GoBuildTagNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
