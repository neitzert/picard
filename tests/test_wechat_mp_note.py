import asyncio, os
import pytest
from picard.adapters.wechat_mp_note_adapter import WechatMpNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WECHAT_MP_TOKEN"),
    reason="WECHAT_MP_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WECHAT_MP_TOKEN"), reason="WECHAT_MP_TOKEN not set")


def test_wechat_mp_note_round_trip():
    async def _run():
        a = WechatMpNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wechat-mp-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WECHAT_MP_TOKEN"), reason="WECHAT_MP_TOKEN not set")


def test_wechat_mp_note_health():
    async def _run():
        a = WechatMpNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
