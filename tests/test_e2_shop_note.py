import asyncio, os
import pytest
from picard.adapters.e2_shop_note_adapter import E2ShopNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("E2_SHOP_TOKEN"),
    reason="E2_SHOP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("E2_SHOP_TOKEN"), reason="E2_SHOP_TOKEN not set")


def test_e2_shop_note_round_trip():
    async def _run():
        a = E2ShopNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "e2-shop-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("E2_SHOP_TOKEN"), reason="E2_SHOP_TOKEN not set")


def test_e2_shop_note_health():
    async def _run():
        a = E2ShopNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
