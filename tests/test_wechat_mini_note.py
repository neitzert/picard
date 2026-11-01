import asyncio, os
import pytest
from picard.adapters.wechat_mini_note_adapter import WechatMiniNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WECHAT_MINI_TOKEN"),
    reason="WECHAT_MINI_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WECHAT_MINI_TOKEN"), reason="WECHAT_MINI_TOKEN not set")


def test_wechat_mini_note_round_trip():
    async def _run():
        a = WechatMiniNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "wechat-mini-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WECHAT_MINI_TOKEN"), reason="WECHAT_MINI_TOKEN not set")


def test_wechat_mini_note_health():
    async def _run():
        a = WechatMiniNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
