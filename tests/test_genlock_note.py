import asyncio, os
import pytest
from picard.adapters.genlock_note_adapter import GenlockNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("GENLOCK_TOKEN"),
    reason="GENLOCK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("GENLOCK_TOKEN"), reason="GENLOCK_TOKEN not set")


def test_genlock_note_round_trip():
    async def _run():
        a = GenlockNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "genlock-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("GENLOCK_TOKEN"), reason="GENLOCK_TOKEN not set")


def test_genlock_note_health():
    async def _run():
        a = GenlockNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
