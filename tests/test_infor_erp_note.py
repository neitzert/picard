import asyncio, os
import pytest
from picard.adapters.infor_erp_note_adapter import InforErpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INFOR_ERP_TOKEN"),
    reason="INFOR_ERP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("INFOR_ERP_TOKEN"), reason="INFOR_ERP_TOKEN not set")


def test_infor_erp_note_round_trip():
    async def _run():
        a = InforErpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "infor-erp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("INFOR_ERP_TOKEN"), reason="INFOR_ERP_TOKEN not set")


def test_infor_erp_note_health():
    async def _run():
        a = InforErpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
