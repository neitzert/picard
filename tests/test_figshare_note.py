import asyncio, os
import pytest
from picard.adapters.figshare_note_adapter import FigshareNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIGSHARE_TOKEN"),
    reason="FIGSHARE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FIGSHARE_TOKEN"), reason="FIGSHARE_TOKEN not set")


def test_figshare_note_round_trip():
    async def _run():
        a = FigshareNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "figshare-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FIGSHARE_TOKEN"), reason="FIGSHARE_TOKEN not set")


def test_figshare_note_health():
    async def _run():
        a = FigshareNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
