import asyncio, os
import pytest
from picard.adapters.huawei_bss_note_adapter import HuaweiBssNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HUAWEI_BSS_TOKEN"),
    reason="HUAWEI_BSS_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HUAWEI_BSS_TOKEN"), reason="HUAWEI_BSS_TOKEN not set")


def test_huawei_bss_note_round_trip():
    async def _run():
        a = HuaweiBssNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "huawei-bss-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HUAWEI_BSS_TOKEN"), reason="HUAWEI_BSS_TOKEN not set")


def test_huawei_bss_note_health():
    async def _run():
        a = HuaweiBssNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
