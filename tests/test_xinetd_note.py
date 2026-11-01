import asyncio, os
import pytest
from picard.adapters.xinetd_note_adapter import XinetdNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("XINETD_TOKEN"),
    reason="XINETD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("XINETD_TOKEN"), reason="XINETD_TOKEN not set")

def test_xinetd_note_round_trip():
    async def _run():
        a = XinetdNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "xinetd-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("XINETD_TOKEN"), reason="XINETD_TOKEN not set")

def test_xinetd_note_health():
    async def _run():
        a = XinetdNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
