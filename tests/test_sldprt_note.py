import asyncio, os
import pytest
from picard.adapters.sldprt_note_adapter import SldprtNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SLDPRT_TOKEN"),
    reason="SLDPRT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("SLDPRT_TOKEN"), reason="SLDPRT_TOKEN not set")


def test_sldprt_note_round_trip():
    async def _run():
        a = SldprtNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sldprt-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SLDPRT_TOKEN"), reason="SLDPRT_TOKEN not set")


def test_sldprt_note_health():
    async def _run():
        a = SldprtNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
