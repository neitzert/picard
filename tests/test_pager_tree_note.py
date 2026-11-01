import asyncio, os
import pytest
from picard.adapters.pager_tree_note_adapter import PagerTreeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAGER_TREE_TOKEN"),
    reason="PAGER_TREE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PAGER_TREE_TOKEN"), reason="PAGER_TREE_TOKEN not set")

def test_pager_tree_note_round_trip():
    async def _run():
        a = PagerTreeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pager-tree-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PAGER_TREE_TOKEN"), reason="PAGER_TREE_TOKEN not set")

def test_pager_tree_note_health():
    async def _run():
        a = PagerTreeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
