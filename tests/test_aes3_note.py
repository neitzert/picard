import asyncio, os
import pytest
from picard.adapters.aes3_note_adapter import Aes3NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AES3_TOKEN"),
    reason="AES3_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AES3_TOKEN"), reason="AES3_TOKEN not set")


def test_aes3_note_round_trip():
    async def _run():
        a = Aes3NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aes3-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AES3_TOKEN"), reason="AES3_TOKEN not set")


def test_aes3_note_health():
    async def _run():
        a = Aes3NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
