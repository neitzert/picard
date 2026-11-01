import asyncio, os
import pytest
from picard.adapters.estes_freight_note_adapter import EstesFreightNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ESTES_FREIGHT_TOKEN"),
    reason="ESTES_FREIGHT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ESTES_FREIGHT_TOKEN"), reason="ESTES_FREIGHT_TOKEN not set")


def test_estes_freight_note_round_trip():
    async def _run():
        a = EstesFreightNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "estes-freight-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ESTES_FREIGHT_TOKEN"), reason="ESTES_FREIGHT_TOKEN not set")


def test_estes_freight_note_health():
    async def _run():
        a = EstesFreightNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
