import asyncio, os
import pytest
from picard.adapters.zen_cart_note_adapter import ZenCartNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZEN_CART_TOKEN"),
    reason="ZEN_CART_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZEN_CART_TOKEN"), reason="ZEN_CART_TOKEN not set")


def test_zen_cart_note_round_trip():
    async def _run():
        a = ZenCartNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zen-cart-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZEN_CART_TOKEN"), reason="ZEN_CART_TOKEN not set")


def test_zen_cart_note_health():
    async def _run():
        a = ZenCartNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
