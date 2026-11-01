import asyncio, os
import pytest
from picard.adapters.h266_sei_note_adapter import H266SeiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("H266_SEI_TOKEN"),
    reason="H266_SEI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("H266_SEI_TOKEN"), reason="H266_SEI_TOKEN not set")


def test_h266_sei_note_round_trip():
    async def _run():
        a = H266SeiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "h266-sei-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("H266_SEI_TOKEN"), reason="H266_SEI_TOKEN not set")


def test_h266_sei_note_health():
    async def _run():
        a = H266SeiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
