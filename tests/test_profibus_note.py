import asyncio, os
import pytest
from picard.adapters.profibus_note_adapter import ProfibusNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PROFIBUS_INTERFACE"),
    reason="PROFIBUS_INTERFACE not set",
)



@pytest.mark.skipif(not os.getenv("PROFIBUS_TOKEN"), reason="PROFIBUS_TOKEN not set")


def test_profibus_note_round_trip():
    async def _run():
        a = ProfibusNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "profibus-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PROFIBUS_TOKEN"), reason="PROFIBUS_TOKEN not set")


def test_profibus_note_health():
    async def _run():
        a = ProfibusNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
