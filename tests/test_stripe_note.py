import asyncio, os
import pytest
from picard.adapters.stripe_note_adapter import StripeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STRIPE_KEY"),
    reason="STRIPE_KEY not set",
)



@pytest.mark.skipif(not os.getenv("STRIPE_KEY"), reason="STRIPE_KEY not set")


def test_stripe_note_round_trip():
    async def _run():
        a = StripeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "stripe-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("STRIPE_KEY"), reason="STRIPE_KEY not set")


def test_stripe_note_health():
    async def _run():
        a = StripeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
