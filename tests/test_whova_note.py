import asyncio, os
import pytest
from picard.adapters.whova_note_adapter import WhovaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WHOVA_TOKEN"),
    reason="WHOVA_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("WHOVA_TOKEN"), reason="WHOVA_TOKEN not set")

def test_whova_note_round_trip():
    async def _run():
        a = WhovaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "whova-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("WHOVA_TOKEN"), reason="WHOVA_TOKEN not set")

def test_whova_note_health():
    async def _run():
        a = WhovaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
