import asyncio, os
import pytest
from picard.adapters.freight_quote_note_adapter import FreightQuoteNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FREIGHT_QUOTE_TOKEN"),
    reason="FREIGHT_QUOTE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FREIGHT_QUOTE_TOKEN"), reason="FREIGHT_QUOTE_TOKEN not set")


def test_freight_quote_note_round_trip():
    async def _run():
        a = FreightQuoteNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "freight-quote-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FREIGHT_QUOTE_TOKEN"), reason="FREIGHT_QUOTE_TOKEN not set")


def test_freight_quote_note_health():
    async def _run():
        a = FreightQuoteNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
