import asyncio, os
import pytest
from picard.adapters.neogeo_note_adapter import NeogeoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NEOGEO_TOKEN"),
    reason="NEOGEO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NEOGEO_TOKEN"), reason="NEOGEO_TOKEN not set")


def test_neogeo_note_round_trip():
    async def _run():
        a = NeogeoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "neogeo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NEOGEO_TOKEN"), reason="NEOGEO_TOKEN not set")


def test_neogeo_note_health():
    async def _run():
        a = NeogeoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
