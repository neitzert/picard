import asyncio, os
import pytest
from picard.adapters.firmex_note_adapter import FirmexNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIRMEX_TOKEN"),
    reason="FIRMEX_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FIRMEX_TOKEN"), reason="FIRMEX_TOKEN not set")

def test_firmex_note_round_trip():
    async def _run():
        a = FirmexNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "firmex-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FIRMEX_TOKEN"), reason="FIRMEX_TOKEN not set")

def test_firmex_note_health():
    async def _run():
        a = FirmexNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
