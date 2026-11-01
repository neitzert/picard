import asyncio, os
import pytest
from picard.adapters.real_green_note_adapter import RealGreenNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("REAL_GREEN_TOKEN"),
    reason="REAL_GREEN_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("REAL_GREEN_TOKEN"), reason="REAL_GREEN_TOKEN not set")


def test_real_green_note_round_trip():
    async def _run():
        a = RealGreenNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "real-green-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("REAL_GREEN_TOKEN"), reason="REAL_GREEN_TOKEN not set")


def test_real_green_note_health():
    async def _run():
        a = RealGreenNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
