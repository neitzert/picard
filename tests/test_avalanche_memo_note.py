import asyncio, os
import pytest
from picard.adapters.avalanche_memo_note_adapter import AvalancheMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("AVALANCHE_MEMO_TOKEN"),
    reason="AVALANCHE_MEMO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("AVALANCHE_MEMO_TOKEN"), reason="AVALANCHE_MEMO_TOKEN not set")

def test_avalanche_memo_note_round_trip():
    async def _run():
        a = AvalancheMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "avalanche-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("AVALANCHE_MEMO_TOKEN"), reason="AVALANCHE_MEMO_TOKEN not set")

def test_avalanche_memo_note_health():
    async def _run():
        a = AvalancheMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
