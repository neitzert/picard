import asyncio, os
import pytest
from picard.adapters.aes67_note_adapter import Aes67NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AES67_TOKEN"),
    reason="AES67_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("AES67_TOKEN"), reason="AES67_TOKEN not set")


def test_aes67_note_round_trip():
    async def _run():
        a = Aes67NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aes67-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("AES67_TOKEN"), reason="AES67_TOKEN not set")


def test_aes67_note_health():
    async def _run():
        a = Aes67NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
