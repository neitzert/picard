import asyncio, os
import pytest
from picard.adapters.handshake_field_note_adapter import HandshakeFieldNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HANDSHAKE_FIELD_TOKEN"),
    reason="HANDSHAKE_FIELD_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HANDSHAKE_FIELD_TOKEN"), reason="HANDSHAKE_FIELD_TOKEN not set")

def test_handshake_field_note_round_trip():
    async def _run():
        a = HandshakeFieldNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "handshake-field-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HANDSHAKE_FIELD_TOKEN"), reason="HANDSHAKE_FIELD_TOKEN not set")

def test_handshake_field_note_health():
    async def _run():
        a = HandshakeFieldNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
