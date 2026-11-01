import asyncio, os
import pytest
from picard.adapters.kdenlive_note_adapter import KdenliveNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KDENLIVE_TOKEN"),
    reason="KDENLIVE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("KDENLIVE_TOKEN"), reason="KDENLIVE_TOKEN not set")


def test_kdenlive_note_round_trip():
    async def _run():
        a = KdenliveNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kdenlive-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("KDENLIVE_TOKEN"), reason="KDENLIVE_TOKEN not set")


def test_kdenlive_note_health():
    async def _run():
        a = KdenliveNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
