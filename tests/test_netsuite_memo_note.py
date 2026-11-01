import asyncio, os
import pytest
from picard.adapters.netsuite_memo_note_adapter import NetsuiteMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NETSUITE_MEMO_TOKEN"),
    reason="NETSUITE_MEMO_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("NETSUITE_MEMO_TOKEN"), reason="NETSUITE_MEMO_TOKEN not set")

def test_netsuite_memo_note_round_trip():
    async def _run():
        a = NetsuiteMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "netsuite-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("NETSUITE_MEMO_TOKEN"), reason="NETSUITE_MEMO_TOKEN not set")

def test_netsuite_memo_note_health():
    async def _run():
        a = NetsuiteMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
