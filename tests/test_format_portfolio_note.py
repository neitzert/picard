import asyncio, os
import pytest
from picard.adapters.format_portfolio_note_adapter import FormatPortfolioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FORMAT_PORTFOLIO_TOKEN"),
    reason="FORMAT_PORTFOLIO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FORMAT_PORTFOLIO_TOKEN"), reason="FORMAT_PORTFOLIO_TOKEN not set")


def test_format_portfolio_note_round_trip():
    async def _run():
        a = FormatPortfolioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "format-portfolio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FORMAT_PORTFOLIO_TOKEN"), reason="FORMAT_PORTFOLIO_TOKEN not set")


def test_format_portfolio_note_health():
    async def _run():
        a = FormatPortfolioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
