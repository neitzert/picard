import asyncio, os
import pytest
from picard.adapters.payoneer_note_adapter import PayoneerNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PAYONEER_TOKEN"),
    reason="PAYONEER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PAYONEER_TOKEN"), reason="PAYONEER_TOKEN not set")


def test_payoneer_note_round_trip():
    async def _run():
        a = PayoneerNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "payoneer-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PAYONEER_TOKEN"), reason="PAYONEER_TOKEN not set")


def test_payoneer_note_health():
    async def _run():
        a = PayoneerNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
