import asyncio, os
import pytest
from picard.adapters.paystack_note_adapter import PaystackNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAYSTACK_TOKEN"),
    reason="PAYSTACK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PAYSTACK_TOKEN"), reason="PAYSTACK_TOKEN not set")

def test_paystack_note_round_trip():
    async def _run():
        a = PaystackNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paystack-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PAYSTACK_TOKEN"), reason="PAYSTACK_TOKEN not set")

def test_paystack_note_health():
    async def _run():
        a = PaystackNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
