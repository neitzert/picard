import asyncio, os
import pytest
from picard.adapters.zcash_memo_note_adapter import ZcashMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ZCASH_MEMO_TOKEN"),
    reason="ZCASH_MEMO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ZCASH_MEMO_TOKEN"), reason="ZCASH_MEMO_TOKEN not set")


def test_zcash_memo_note_round_trip():
    async def _run():
        a = ZcashMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "zcash-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ZCASH_MEMO_TOKEN"), reason="ZCASH_MEMO_TOKEN not set")


def test_zcash_memo_note_health():
    async def _run():
        a = ZcashMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
