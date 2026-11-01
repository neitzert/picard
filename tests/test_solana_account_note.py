import asyncio, os
import pytest
from picard.adapters.solana_account_note_adapter import SolanaAccountNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SOLANA_RPC_URL"),
    reason="SOLANA_RPC_URL not set",
)



@pytest.mark.skipif(not os.getenv("SOLANA_ACCOUNT_TOKEN"), reason="SOLANA_ACCOUNT_TOKEN not set")


def test_solana_account_note_round_trip():
    async def _run():
        a = SolanaAccountNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "solana-account-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SOLANA_ACCOUNT_TOKEN"), reason="SOLANA_ACCOUNT_TOKEN not set")


def test_solana_account_note_health():
    async def _run():
        a = SolanaAccountNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
