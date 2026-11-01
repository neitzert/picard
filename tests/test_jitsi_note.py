import asyncio, os
import pytest
from picard.adapters.jitsi_note_adapter import JitsiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("JITSI_TOKEN"),
    reason="JITSI_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("JITSI_TOKEN"), reason="JITSI_TOKEN not set")

def test_jitsi_note_round_trip():
    async def _run():
        a = JitsiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "jitsi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("JITSI_TOKEN"), reason="JITSI_TOKEN not set")

def test_jitsi_note_health():
    async def _run():
        a = JitsiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
