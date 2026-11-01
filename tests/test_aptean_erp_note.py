import asyncio, os
import pytest
from picard.adapters.aptean_erp_note_adapter import ApteanErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("APTEAN_ERP_TOKEN"),
    reason="APTEAN_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("APTEAN_ERP_TOKEN"), reason="APTEAN_ERP_TOKEN not set")


def test_aptean_erp_note_round_trip():
    async def _run():
        a = ApteanErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "aptean-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("APTEAN_ERP_TOKEN"), reason="APTEAN_ERP_TOKEN not set")


def test_aptean_erp_note_health():
    async def _run():
        a = ApteanErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
