import asyncio, os
import pytest
from picard.adapters.chronicle_note_adapter import ChronicleNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CHRONICLE_TOKEN"),
    reason="CHRONICLE_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CHRONICLE_TOKEN"), reason="CHRONICLE_TOKEN not set")


def test_chronicle_note_round_trip():
    async def _run():
        a = ChronicleNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "chronicle-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CHRONICLE_TOKEN"), reason="CHRONICLE_TOKEN not set")


def test_chronicle_note_health():
    async def _run():
        a = ChronicleNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
