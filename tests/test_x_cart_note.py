import asyncio, os
import pytest
from picard.adapters.x_cart_note_adapter import XCartNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("X_CART_TOKEN"),
    reason="X_CART_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("X_CART_TOKEN"), reason="X_CART_TOKEN not set")


def test_x_cart_note_round_trip():
    async def _run():
        a = XCartNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "x-cart-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("X_CART_TOKEN"), reason="X_CART_TOKEN not set")


def test_x_cart_note_health():
    async def _run():
        a = XCartNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
