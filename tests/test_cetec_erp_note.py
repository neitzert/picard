import asyncio, os
import pytest
from picard.adapters.cetec_erp_note_adapter import CetecErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CETEC_ERP_TOKEN"),
    reason="CETEC_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("CETEC_ERP_TOKEN"), reason="CETEC_ERP_TOKEN not set")


def test_cetec_erp_note_round_trip():
    async def _run():
        a = CetecErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cetec-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("CETEC_ERP_TOKEN"), reason="CETEC_ERP_TOKEN not set")


def test_cetec_erp_note_health():
    async def _run():
        a = CetecErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
