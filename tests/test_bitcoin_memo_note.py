import asyncio, os
import pytest
from picard.adapters.bitcoin_memo_note_adapter import BitcoinMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BITCOIN_RPC_URL"),
    reason="BITCOIN_RPC_URL not set",
)



@pytest.mark.skipif(not os.getenv("BITCOIN_MEMO_TOKEN"), reason="BITCOIN_MEMO_TOKEN not set")


def test_bitcoin_memo_note_round_trip():
    async def _run():
        a = BitcoinMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "bitcoin-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BITCOIN_MEMO_TOKEN"), reason="BITCOIN_MEMO_TOKEN not set")


def test_bitcoin_memo_note_health():
    async def _run():
        a = BitcoinMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
