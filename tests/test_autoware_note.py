import asyncio, os
import pytest
from picard.adapters.autoware_note_adapter import AutowareNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AUTOWARE_TOKEN"),
    reason="AUTOWARE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AUTOWARE_TOKEN"), reason="AUTOWARE_TOKEN not set")

def test_autoware_note_round_trip():
    async def _run():
        a = AutowareNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "autoware-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AUTOWARE_TOKEN"), reason="AUTOWARE_TOKEN not set")

def test_autoware_note_health():
    async def _run():
        a = AutowareNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
