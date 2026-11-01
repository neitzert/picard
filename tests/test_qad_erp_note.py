import asyncio, os
import pytest
from picard.adapters.qad_erp_note_adapter import QadErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("QAD_ERP_TOKEN"),
    reason="QAD_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("QAD_ERP_TOKEN"), reason="QAD_ERP_TOKEN not set")


def test_qad_erp_note_round_trip():
    async def _run():
        a = QadErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "qad-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("QAD_ERP_TOKEN"), reason="QAD_ERP_TOKEN not set")


def test_qad_erp_note_health():
    async def _run():
        a = QadErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
