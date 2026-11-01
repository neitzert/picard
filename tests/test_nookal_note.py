import asyncio, os
import pytest
from picard.adapters.nookal_note_adapter import NookalNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NOOKAL_TOKEN"),
    reason="NOOKAL_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NOOKAL_TOKEN"), reason="NOOKAL_TOKEN not set")


def test_nookal_note_round_trip():
    async def _run():
        a = NookalNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "nookal-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NOOKAL_TOKEN"), reason="NOOKAL_TOKEN not set")


def test_nookal_note_health():
    async def _run():
        a = NookalNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
