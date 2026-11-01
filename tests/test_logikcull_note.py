import asyncio, os
import pytest
from picard.adapters.logikcull_note_adapter import LogikcullNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LOGIKCULL_TOKEN"),
    reason="LOGIKCULL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LOGIKCULL_TOKEN"), reason="LOGIKCULL_TOKEN not set")


def test_logikcull_note_round_trip():
    async def _run():
        a = LogikcullNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "logikcull-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LOGIKCULL_TOKEN"), reason="LOGIKCULL_TOKEN not set")


def test_logikcull_note_health():
    async def _run():
        a = LogikcullNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
