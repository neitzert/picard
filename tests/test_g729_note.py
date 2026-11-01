import asyncio, os
import pytest
from picard.adapters.g729_note_adapter import G729NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("G729_TOKEN"),
    reason="G729_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("G729_TOKEN"), reason="G729_TOKEN not set")


def test_g729_note_round_trip():
    async def _run():
        a = G729NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "g729-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("G729_TOKEN"), reason="G729_TOKEN not set")


def test_g729_note_health():
    async def _run():
        a = G729NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
