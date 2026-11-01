import asyncio, os
import pytest
from picard.adapters.xiso_note_adapter import XisoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("XISO_TOKEN"),
    reason="XISO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("XISO_TOKEN"), reason="XISO_TOKEN not set")


def test_xiso_note_round_trip():
    async def _run():
        a = XisoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xiso-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("XISO_TOKEN"), reason="XISO_TOKEN not set")


def test_xiso_note_health():
    async def _run():
        a = XisoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
