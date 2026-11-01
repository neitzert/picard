import asyncio, os
import pytest
from picard.adapters.logiwa_wms_note_adapter import LogiwaWmsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LOGIWA_WMS_TOKEN"),
    reason="LOGIWA_WMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LOGIWA_WMS_TOKEN"), reason="LOGIWA_WMS_TOKEN not set")


def test_logiwa_wms_note_round_trip():
    async def _run():
        a = LogiwaWmsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "logiwa-wms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LOGIWA_WMS_TOKEN"), reason="LOGIWA_WMS_TOKEN not set")


def test_logiwa_wms_note_health():
    async def _run():
        a = LogiwaWmsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
