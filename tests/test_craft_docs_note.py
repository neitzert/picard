import asyncio, os
import pytest
from picard.adapters.craft_docs_note_adapter import CraftDocsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CRAFT_DOCS_TOKEN"),
    reason="CRAFT_DOCS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CRAFT_DOCS_TOKEN"), reason="CRAFT_DOCS_TOKEN not set")


def test_craft_docs_note_round_trip():
    async def _run():
        a = CraftDocsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "craft-docs-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CRAFT_DOCS_TOKEN"), reason="CRAFT_DOCS_TOKEN not set")


def test_craft_docs_note_health():
    async def _run():
        a = CraftDocsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
