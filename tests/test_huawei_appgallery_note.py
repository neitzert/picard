import asyncio, os
import pytest
from picard.adapters.huawei_appgallery_note_adapter import HuaweiAppgalleryNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HUAWEI_APPGALLERY_TOKEN"),
    reason="HUAWEI_APPGALLERY_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HUAWEI_APPGALLERY_TOKEN"), reason="HUAWEI_APPGALLERY_TOKEN not set")

def test_huawei_appgallery_note_round_trip():
    async def _run():
        a = HuaweiAppgalleryNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "huawei-appgallery-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HUAWEI_APPGALLERY_TOKEN"), reason="HUAWEI_APPGALLERY_TOKEN not set")

def test_huawei_appgallery_note_health():
    async def _run():
        a = HuaweiAppgalleryNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
