import asyncio, os
import pytest, pytest
from picard.adapters.dealer_com_note_adapter import DealerComNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DEALER_COM_TOKEN"),
    reason="DEALER_COM_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("DEALER_COM_TOKEN"), reason="DEALER_COM_TOKEN not set")


def test_dealer_com_note_round_trip():
    async def _run():
        a = DealerComNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "dealer-com-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEALER_COM_TOKEN"), reason="DEALER_COM_TOKEN not set")


def test_dealer_com_note_health():
    async def _run():
        a = DealerComNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("DEALER_COM_TOKEN"), reason="DEALER_COM_TOKEN not set")


def test_dealer_com_note_list():
    async def _run():
        a = DealerComNoteAdapter()
        ref = await a.write_chunk("PCHK:2:manifest99:0:0:1:dGVzdA==")
        chunks = await a.list_chunks("manifest99")
        assert len(chunks) >= 1
        assert any(r.adapter_name == "dealer-com-note" for r in chunks)
    asyncio.run(_run())
