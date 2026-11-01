import asyncio, os
import pytest
from picard.adapters.shoptech_e2_note_adapter import ShoptechE2NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SHOPTECH_E2_TOKEN"),
    reason="SHOPTECH_E2_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SHOPTECH_E2_TOKEN"), reason="SHOPTECH_E2_TOKEN not set")


def test_shoptech_e2_note_round_trip():
    async def _run():
        a = ShoptechE2NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "shoptech-e2-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SHOPTECH_E2_TOKEN"), reason="SHOPTECH_E2_TOKEN not set")


def test_shoptech_e2_note_health():
    async def _run():
        a = ShoptechE2NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
