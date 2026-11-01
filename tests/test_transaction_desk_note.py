import asyncio, os
import pytest
from picard.adapters.transaction_desk_note_adapter import TransactionDeskNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TRANSACTION_DESK_TOKEN"),
    reason="TRANSACTION_DESK_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TRANSACTION_DESK_TOKEN"), reason="TRANSACTION_DESK_TOKEN not set")


def test_transaction_desk_note_round_trip():
    async def _run():
        a = TransactionDeskNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "transaction-desk-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TRANSACTION_DESK_TOKEN"), reason="TRANSACTION_DESK_TOKEN not set")


def test_transaction_desk_note_health():
    async def _run():
        a = TransactionDeskNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
