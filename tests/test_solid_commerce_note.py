import asyncio, os
import pytest
from picard.adapters.solid_commerce_note_adapter import SolidCommerceNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOLID_COMMERCE_TOKEN"),
    reason="SOLID_COMMERCE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SOLID_COMMERCE_TOKEN"), reason="SOLID_COMMERCE_TOKEN not set")

def test_solid_commerce_note_round_trip():
    async def _run():
        a = SolidCommerceNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "solid-commerce-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SOLID_COMMERCE_TOKEN"), reason="SOLID_COMMERCE_TOKEN not set")

def test_solid_commerce_note_health():
    async def _run():
        a = SolidCommerceNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
