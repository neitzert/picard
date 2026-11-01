import asyncio, os
import pytest
from picard.adapters.kitomba_note_adapter import KitombaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KITOMBA_TOKEN"),
    reason="KITOMBA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KITOMBA_TOKEN"), reason="KITOMBA_TOKEN not set")


def test_kitomba_note_round_trip():
    async def _run():
        a = KitombaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kitomba-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KITOMBA_TOKEN"), reason="KITOMBA_TOKEN not set")


def test_kitomba_note_health():
    async def _run():
        a = KitombaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
