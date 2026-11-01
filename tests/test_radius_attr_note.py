import asyncio, os
import pytest
from picard.adapters.radius_attr_note_adapter import RadiusAttrNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("RADIUS_ATTR_TOKEN"),
    reason="RADIUS_ATTR_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("RADIUS_ATTR_TOKEN"), reason="RADIUS_ATTR_TOKEN not set")

def test_radius_attr_note_round_trip():
    async def _run():
        a = RadiusAttrNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "radius-attr-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("RADIUS_ATTR_TOKEN"), reason="RADIUS_ATTR_TOKEN not set")

def test_radius_attr_note_health():
    async def _run():
        a = RadiusAttrNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
