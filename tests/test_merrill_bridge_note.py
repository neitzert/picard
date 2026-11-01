import asyncio, os
import pytest
from picard.adapters.merrill_bridge_note_adapter import MerrillBridgeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MERRILL_BRIDGE_TOKEN"),
    reason="MERRILL_BRIDGE_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MERRILL_BRIDGE_TOKEN"), reason="MERRILL_BRIDGE_TOKEN not set")

def test_merrill_bridge_note_round_trip():
    async def _run():
        a = MerrillBridgeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "merrill-bridge-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MERRILL_BRIDGE_TOKEN"), reason="MERRILL_BRIDGE_TOKEN not set")

def test_merrill_bridge_note_health():
    async def _run():
        a = MerrillBridgeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
