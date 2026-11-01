import asyncio, os
import pytest
from picard.adapters.shift4shop_note_adapter import Shift4shopNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHIFT4SHOP_TOKEN"),
    reason="SHIFT4SHOP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHIFT4SHOP_TOKEN"), reason="SHIFT4SHOP_TOKEN not set")


def test_shift4shop_note_round_trip():
    async def _run():
        a = Shift4shopNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shift4shop-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHIFT4SHOP_TOKEN"), reason="SHIFT4SHOP_TOKEN not set")


def test_shift4shop_note_health():
    async def _run():
        a = Shift4shopNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
