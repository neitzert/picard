import asyncio, os
import pytest
from picard.adapters.yahoo_japan_note_adapter import YahooJapanNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("YAHOO_JAPAN_TOKEN"),
    reason="YAHOO_JAPAN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("YAHOO_JAPAN_TOKEN"), reason="YAHOO_JAPAN_TOKEN not set")


def test_yahoo_japan_note_round_trip():
    async def _run():
        a = YahooJapanNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "yahoo-japan-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("YAHOO_JAPAN_TOKEN"), reason="YAHOO_JAPAN_TOKEN not set")


def test_yahoo_japan_note_health():
    async def _run():
        a = YahooJapanNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
