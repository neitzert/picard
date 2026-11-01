import asyncio, os
import pytest
from picard.adapters.paradox_note_adapter import ParadoxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PARADOX_TOKEN"),
    reason="PARADOX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PARADOX_TOKEN"), reason="PARADOX_TOKEN not set")


def test_paradox_note_round_trip():
    async def _run():
        a = ParadoxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paradox-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PARADOX_TOKEN"), reason="PARADOX_TOKEN not set")


def test_paradox_note_health():
    async def _run():
        a = ParadoxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
