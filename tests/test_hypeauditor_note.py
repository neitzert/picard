import asyncio, os
import pytest
from picard.adapters.hypeauditor_note_adapter import HypeauditorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("HYPEAUDITOR_TOKEN"), reason="HYPEAUDITOR_TOKEN not set")

def test_hypeauditor_note_round_trip():
    async def _run():
        a = HypeauditorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hypeauditor-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HYPEAUDITOR_TOKEN"), reason="HYPEAUDITOR_TOKEN not set")

def test_hypeauditor_note_health():
    async def _run():
        a = HypeauditorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
