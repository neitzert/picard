import asyncio, os
import pytest
from picard.adapters.laz_note_adapter import LazNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LAZ_TOKEN"),
    reason="LAZ_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LAZ_TOKEN"), reason="LAZ_TOKEN not set")


def test_laz_note_round_trip():
    async def _run():
        a = LazNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "laz-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LAZ_TOKEN"), reason="LAZ_TOKEN not set")


def test_laz_note_health():
    async def _run():
        a = LazNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
