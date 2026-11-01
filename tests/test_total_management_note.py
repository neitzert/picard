import asyncio, os
import pytest
from picard.adapters.total_management_note_adapter import TotalManagementNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TOTAL_MANAGEMENT_TOKEN"),
    reason="TOTAL_MANAGEMENT_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TOTAL_MANAGEMENT_TOKEN"), reason="TOTAL_MANAGEMENT_TOKEN not set")


def test_total_management_note_round_trip():
    async def _run():
        a = TotalManagementNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "total-management-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TOTAL_MANAGEMENT_TOKEN"), reason="TOTAL_MANAGEMENT_TOKEN not set")


def test_total_management_note_health():
    async def _run():
        a = TotalManagementNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
