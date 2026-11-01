import asyncio, os
import pytest
from picard.adapters.asset_bank_note_adapter import AssetBankNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SSE_URL"),
    reason="SSE_URL not set",
)



@pytest.mark.skipif(not os.getenv("ASSET_BANK_TOKEN"), reason="ASSET_BANK_TOKEN not set")


def test_asset_bank_note_round_trip():
    async def _run():
        a = AssetBankNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "asset-bank-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ASSET_BANK_TOKEN"), reason="ASSET_BANK_TOKEN not set")


def test_asset_bank_note_health():
    async def _run():
        a = AssetBankNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
