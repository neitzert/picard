import asyncio, os
import pytest
from picard.adapters.visibility_erp_note_adapter import VisibilityErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("VISIBILITY_ERP_TOKEN"),
    reason="VISIBILITY_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("VISIBILITY_ERP_TOKEN"), reason="VISIBILITY_ERP_TOKEN not set")


def test_visibility_erp_note_round_trip():
    async def _run():
        a = VisibilityErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "visibility-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("VISIBILITY_ERP_TOKEN"), reason="VISIBILITY_ERP_TOKEN not set")


def test_visibility_erp_note_health():
    async def _run():
        a = VisibilityErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
