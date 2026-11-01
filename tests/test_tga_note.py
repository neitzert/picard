import asyncio, os
import pytest
from picard.adapters.tga_note_adapter import TgaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TGA_TOKEN"),
    reason="TGA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TGA_TOKEN"), reason="TGA_TOKEN not set")


def test_tga_note_round_trip():
    async def _run():
        a = TgaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tga-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TGA_TOKEN"), reason="TGA_TOKEN not set")


def test_tga_note_health():
    async def _run():
        a = TgaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
