import asyncio, os
import pytest
from picard.adapters.fibre_channel_note_adapter import FibreChannelNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FIBRE_CHANNEL_TOKEN"),
    reason="FIBRE_CHANNEL_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FIBRE_CHANNEL_TOKEN"), reason="FIBRE_CHANNEL_TOKEN not set")

def test_fibre_channel_note_round_trip():
    async def _run():
        a = FibreChannelNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fibre-channel-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FIBRE_CHANNEL_TOKEN"), reason="FIBRE_CHANNEL_TOKEN not set")

def test_fibre_channel_note_health():
    async def _run():
        a = FibreChannelNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
