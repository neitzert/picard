import asyncio, os
import pytest
from picard.adapters.reflector_note_adapter import ReflectorNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOR_SOCKS_PORT"),
    reason="TOR_SOCKS_PORT not set",
)


@pytest.mark.skipif(not os.getenv("REFLECTOR_TOKEN"), reason="REFLECTOR_TOKEN not set")

def test_reflector_note_round_trip():
    async def _run():
        a = ReflectorNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "reflector-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("REFLECTOR_TOKEN"), reason="REFLECTOR_TOKEN not set")

def test_reflector_note_health():
    async def _run():
        a = ReflectorNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
