import asyncio, os
import pytest
from picard.adapters.wiki_js_note_adapter import WikiJsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WIKI_JS_TOKEN"),
    reason="WIKI_JS_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WIKI_JS_TOKEN"), reason="WIKI_JS_TOKEN not set")

def test_wiki_js_note_round_trip():
    async def _run():
        a = WikiJsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wiki-js-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WIKI_JS_TOKEN"), reason="WIKI_JS_TOKEN not set")

def test_wiki_js_note_health():
    async def _run():
        a = WikiJsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
