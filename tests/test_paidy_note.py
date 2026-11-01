import asyncio, os
import pytest
from picard.adapters.paidy_note_adapter import PaidyNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAIDY_TOKEN"),
    reason="PAIDY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("PAIDY_TOKEN"), reason="PAIDY_TOKEN not set")

def test_paidy_note_round_trip():
    async def _run():
        a = PaidyNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "paidy-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("PAIDY_TOKEN"), reason="PAIDY_TOKEN not set")

def test_paidy_note_health():
    async def _run():
        a = PaidyNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
