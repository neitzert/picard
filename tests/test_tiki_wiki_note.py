import asyncio, os
import pytest
from picard.adapters.tiki_wiki_note_adapter import TikiWikiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TIKI_WIKI_TOKEN"),
    reason="TIKI_WIKI_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("TIKI_WIKI_TOKEN"), reason="TIKI_WIKI_TOKEN not set")

def test_tiki_wiki_note_round_trip():
    async def _run():
        a = TikiWikiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tiki-wiki-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("TIKI_WIKI_TOKEN"), reason="TIKI_WIKI_TOKEN not set")

def test_tiki_wiki_note_health():
    async def _run():
        a = TikiWikiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
