import asyncio, os
import pytest
from picard.adapters.gumtree_note_adapter import GumtreeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GUMTREE_TOKEN"),
    reason="GUMTREE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GUMTREE_TOKEN"), reason="GUMTREE_TOKEN not set")


def test_gumtree_note_round_trip():
    async def _run():
        a = GumtreeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "gumtree-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GUMTREE_TOKEN"), reason="GUMTREE_TOKEN not set")


def test_gumtree_note_health():
    async def _run():
        a = GumtreeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
