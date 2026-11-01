import asyncio, os
import pytest
from picard.adapters.latitude_wms_note_adapter import LatitudeWmsNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("LATITUDE_WMS_TOKEN"),
    reason="LATITUDE_WMS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("LATITUDE_WMS_TOKEN"), reason="LATITUDE_WMS_TOKEN not set")


def test_latitude_wms_note_round_trip():
    async def _run():
        a = LatitudeWmsNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "latitude-wms-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("LATITUDE_WMS_TOKEN"), reason="LATITUDE_WMS_TOKEN not set")


def test_latitude_wms_note_health():
    async def _run():
        a = LatitudeWmsNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
