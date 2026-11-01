import asyncio, os
import pytest
from picard.adapters.melio_note_adapter import MelioNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MELIO_TOKEN"),
    reason="MELIO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MELIO_TOKEN"), reason="MELIO_TOKEN not set")


def test_melio_note_round_trip():
    async def _run():
        a = MelioNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "melio-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MELIO_TOKEN"), reason="MELIO_TOKEN not set")


def test_melio_note_health():
    async def _run():
        a = MelioNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
