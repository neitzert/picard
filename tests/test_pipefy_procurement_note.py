import asyncio, os
import pytest
from picard.adapters.pipefy_procurement_note_adapter import PipefyProcurementNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("PIPEFY_PROCUREMENT_TOKEN"),
    reason="PIPEFY_PROCUREMENT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("PIPEFY_PROCUREMENT_TOKEN"), reason="PIPEFY_PROCUREMENT_TOKEN not set")


def test_pipefy_procurement_note_round_trip():
    async def _run():
        a = PipefyProcurementNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "pipefy-procurement-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("PIPEFY_PROCUREMENT_TOKEN"), reason="PIPEFY_PROCUREMENT_TOKEN not set")


def test_pipefy_procurement_note_health():
    async def _run():
        a = PipefyProcurementNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
