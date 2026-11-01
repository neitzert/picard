import asyncio, os
import pytest
from picard.adapters.enel_x_note_adapter import EnelXNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ENEL_X_TOKEN"),
    reason="ENEL_X_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ENEL_X_TOKEN"), reason="ENEL_X_TOKEN not set")


def test_enel_x_note_round_trip():
    async def _run():
        a = EnelXNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "enel-x-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ENEL_X_TOKEN"), reason="ENEL_X_TOKEN not set")


def test_enel_x_note_health():
    async def _run():
        a = EnelXNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
