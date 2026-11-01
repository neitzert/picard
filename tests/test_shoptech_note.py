import asyncio, os
import pytest
from picard.adapters.shoptech_note_adapter import ShoptechNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHOPTECH_TOKEN"),
    reason="SHOPTECH_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHOPTECH_TOKEN"), reason="SHOPTECH_TOKEN not set")


def test_shoptech_note_round_trip():
    async def _run():
        a = ShoptechNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shoptech-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHOPTECH_TOKEN"), reason="SHOPTECH_TOKEN not set")


def test_shoptech_note_health():
    async def _run():
        a = ShoptechNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
