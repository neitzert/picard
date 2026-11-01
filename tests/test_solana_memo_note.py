import asyncio, os
import pytest
from picard.adapters.solana_memo_note_adapter import SolanaMemoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOLANA_RPC_URL"),
    reason="SOLANA_RPC_URL not set",
)



@pytest.mark.skipif(not os.getenv("SOLANA_MEMO_TOKEN"), reason="SOLANA_MEMO_TOKEN not set")


def test_solana_memo_note_round_trip():
    async def _run():
        a = SolanaMemoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "solana-memo-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SOLANA_MEMO_TOKEN"), reason="SOLANA_MEMO_TOKEN not set")


def test_solana_memo_note_health():
    async def _run():
        a = SolanaMemoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
