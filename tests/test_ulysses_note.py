import asyncio, os
import pytest
from picard.adapters.ulysses_note_adapter import UlyssesNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SSE_URL"),
    reason="SSE_URL not set",
)



@pytest.mark.skipif(not os.getenv("ULYSSES_TOKEN"), reason="ULYSSES_TOKEN not set")


def test_ulysses_note_round_trip():
    async def _run():
        a = UlyssesNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "ulysses-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ULYSSES_TOKEN"), reason="ULYSSES_TOKEN not set")


def test_ulysses_note_health():
    async def _run():
        a = UlyssesNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
