import asyncio, os
import pytest
from picard.adapters.checkout_com_note_adapter import CheckoutComNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHECKOUT_COM_TOKEN"),
    reason="CHECKOUT_COM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CHECKOUT_COM_TOKEN"), reason="CHECKOUT_COM_TOKEN not set")


def test_checkout_com_note_round_trip():
    async def _run():
        a = CheckoutComNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "checkout-com-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CHECKOUT_COM_TOKEN"), reason="CHECKOUT_COM_TOKEN not set")


def test_checkout_com_note_health():
    async def _run():
        a = CheckoutComNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
