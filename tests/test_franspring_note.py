import asyncio, os
import pytest
from picard.adapters.franspring_note_adapter import FranspringNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FRANSPRING_TOKEN"),
    reason="FRANSPRING_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FRANSPRING_TOKEN"), reason="FRANSPRING_TOKEN not set")

def test_franspring_note_round_trip():
    async def _run():
        a = FranspringNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "franspring-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FRANSPRING_TOKEN"), reason="FRANSPRING_TOKEN not set")

def test_franspring_note_health():
    async def _run():
        a = FranspringNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
