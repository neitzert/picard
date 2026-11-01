import asyncio, os
import pytest
from picard.adapters.cronitor_note_adapter import CronitorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("CRONITOR_TOKEN"), reason="CRONITOR_TOKEN not set")

def test_cronitor_note_round_trip():
    async def _run():
        a = CronitorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cronitor-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CRONITOR_TOKEN"), reason="CRONITOR_TOKEN not set")

def test_cronitor_note_health():
    async def _run():
        a = CronitorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
