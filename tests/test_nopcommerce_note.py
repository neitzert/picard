import asyncio, os
import pytest
from picard.adapters.nopcommerce_note_adapter import NopcommerceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NOPCOMMERCE_TOKEN"),
    reason="NOPCOMMERCE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NOPCOMMERCE_TOKEN"), reason="NOPCOMMERCE_TOKEN not set")


def test_nopcommerce_note_round_trip():
    async def _run():
        a = NopcommerceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nopcommerce-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NOPCOMMERCE_TOKEN"), reason="NOPCOMMERCE_TOKEN not set")


def test_nopcommerce_note_health():
    async def _run():
        a = NopcommerceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
