import asyncio, os
import pytest
from picard.adapters.stova_note_adapter import StovaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("STOVA_TOKEN"),
    reason="STOVA_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("STOVA_TOKEN"), reason="STOVA_TOKEN not set")

def test_stova_note_round_trip():
    async def _run():
        a = StovaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "stova-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("STOVA_TOKEN"), reason="STOVA_TOKEN not set")

def test_stova_note_health():
    async def _run():
        a = StovaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
