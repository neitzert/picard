import asyncio, os
import pytest
from picard.adapters.clojure_lein_note_adapter import ClojureLeinNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CLOJURE_LEIN_TOKEN"),
    reason="CLOJURE_LEIN_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CLOJURE_LEIN_TOKEN"), reason="CLOJURE_LEIN_TOKEN not set")

def test_clojure_lein_note_round_trip():
    async def _run():
        a = ClojureLeinNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "clojure-lein-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CLOJURE_LEIN_TOKEN"), reason="CLOJURE_LEIN_TOKEN not set")

def test_clojure_lein_note_health():
    async def _run():
        a = ClojureLeinNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
