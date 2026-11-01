import asyncio, os
import pytest
from picard.adapters.dogecoin_memo_note_adapter import DogecoinMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DOGECOIN_MEMO_TOKEN"),
    reason="DOGECOIN_MEMO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DOGECOIN_MEMO_TOKEN"), reason="DOGECOIN_MEMO_TOKEN not set")


def test_dogecoin_memo_note_round_trip():
    async def _run():
        a = DogecoinMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dogecoin-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DOGECOIN_MEMO_TOKEN"), reason="DOGECOIN_MEMO_TOKEN not set")


def test_dogecoin_memo_note_health():
    async def _run():
        a = DogecoinMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
