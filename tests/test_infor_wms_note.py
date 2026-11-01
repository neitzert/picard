import asyncio, os
import pytest
from picard.adapters.infor_wms_note_adapter import InforWmsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("INFOR_WMS_TOKEN"),
    reason="INFOR_WMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("INFOR_WMS_TOKEN"), reason="INFOR_WMS_TOKEN not set")


def test_infor_wms_note_round_trip():
    async def _run():
        a = InforWmsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "infor-wms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("INFOR_WMS_TOKEN"), reason="INFOR_WMS_TOKEN not set")


def test_infor_wms_note_health():
    async def _run():
        a = InforWmsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
