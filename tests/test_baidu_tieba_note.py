import asyncio, os
import pytest
from picard.adapters.baidu_tieba_note_adapter import BaiduTiebaNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BAIDU_TIEBA_TOKEN"),
    reason="BAIDU_TIEBA_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("BAIDU_TIEBA_TOKEN"), reason="BAIDU_TIEBA_TOKEN not set")


def test_baidu_tieba_note_round_trip():
    async def _run():
        a = BaiduTiebaNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "baidu-tieba-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("BAIDU_TIEBA_TOKEN"), reason="BAIDU_TIEBA_TOKEN not set")


def test_baidu_tieba_note_health():
    async def _run():
        a = BaiduTiebaNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
