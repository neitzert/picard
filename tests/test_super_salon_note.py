import asyncio, os
import pytest
from picard.adapters.super_salon_note_adapter import SuperSalonNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SUPER_SALON_TOKEN"),
    reason="SUPER_SALON_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SUPER_SALON_TOKEN"), reason="SUPER_SALON_TOKEN not set")


def test_super_salon_note_round_trip():
    async def _run():
        a = SuperSalonNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "super-salon-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SUPER_SALON_TOKEN"), reason="SUPER_SALON_TOKEN not set")


def test_super_salon_note_health():
    async def _run():
        a = SuperSalonNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
