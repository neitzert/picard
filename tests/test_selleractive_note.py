import asyncio, os
import pytest
from picard.adapters.selleractive_note_adapter import SelleractiveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SELLERACTIVE_TOKEN"),
    reason="SELLERACTIVE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SELLERACTIVE_TOKEN"), reason="SELLERACTIVE_TOKEN not set")


def test_selleractive_note_round_trip():
    async def _run():
        a = SelleractiveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "selleractive-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SELLERACTIVE_TOKEN"), reason="SELLERACTIVE_TOKEN not set")


def test_selleractive_note_health():
    async def _run():
        a = SelleractiveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
