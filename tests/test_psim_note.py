import asyncio, os
import pytest
from picard.adapters.psim_note_adapter import PsimNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PSIM_TOKEN"),
    reason="PSIM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PSIM_TOKEN"), reason="PSIM_TOKEN not set")


def test_psim_note_round_trip():
    async def _run():
        a = PsimNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "psim-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PSIM_TOKEN"), reason="PSIM_TOKEN not set")


def test_psim_note_health():
    async def _run():
        a = PsimNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
