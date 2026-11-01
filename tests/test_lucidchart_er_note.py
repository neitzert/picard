import asyncio, os
import pytest
from picard.adapters.lucidchart_er_note_adapter import LucidchartErNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LUCIDCHART_ER_TOKEN"),
    reason="LUCIDCHART_ER_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("LUCIDCHART_ER_TOKEN"), reason="LUCIDCHART_ER_TOKEN not set")

def test_lucidchart_er_note_round_trip():
    async def _run():
        a = LucidchartErNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "lucidchart-er-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("LUCIDCHART_ER_TOKEN"), reason="LUCIDCHART_ER_TOKEN not set")

def test_lucidchart_er_note_health():
    async def _run():
        a = LucidchartErNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
