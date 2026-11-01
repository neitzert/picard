import asyncio, os
import pytest
from picard.adapters.millenium32_note_adapter import Millenium32NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MILLENIUM32_TOKEN"),
    reason="MILLENIUM32_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MILLENIUM32_TOKEN"), reason="MILLENIUM32_TOKEN not set")


def test_millenium32_note_round_trip():
    async def _run():
        a = Millenium32NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "millenium32-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MILLENIUM32_TOKEN"), reason="MILLENIUM32_TOKEN not set")


def test_millenium32_note_health():
    async def _run():
        a = Millenium32NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
