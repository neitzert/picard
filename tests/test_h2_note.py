import asyncio, os
import pytest
from picard.adapters.h2_note_adapter import H2NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("H2_TOKEN"),
    reason="H2_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("H2_TOKEN"), reason="H2_TOKEN not set")


def test_h2_note_round_trip():
    async def _run():
        a = H2NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "h2-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("H2_TOKEN"), reason="H2_TOKEN not set")


def test_h2_note_health():
    async def _run():
        a = H2NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
