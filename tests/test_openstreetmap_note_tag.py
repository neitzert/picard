import asyncio, os
import pytest
from picard.adapters.openstreetmap_note_tag_adapter import OpenstreetmapNoteTagAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENSTREETMAP_TAG_TOKEN"),
    reason="OPENSTREETMAP_TAG_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("OPENSTREETMAP_TAG_TOKEN"), reason="OPENSTREETMAP_TAG_TOKEN not set")


def test_openstreetmap_note_tag_round_trip():
    async def _run():
        a = OpenstreetmapNoteTagAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "openstreetmap-note-tag"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("OPENSTREETMAP_TAG_TOKEN"), reason="OPENSTREETMAP_TAG_TOKEN not set")


def test_openstreetmap_note_tag_health():
    async def _run():
        a = OpenstreetmapNoteTagAdapter()
        assert await a.health_check()
    asyncio.run(_run())
