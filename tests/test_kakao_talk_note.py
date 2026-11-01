import asyncio, os
import pytest
from picard.adapters.kakao_talk_note_adapter import KakaoTalkNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("KAKAO_TALK_TOKEN"),
    reason="KAKAO_TALK_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("KAKAO_TALK_TOKEN"), reason="KAKAO_TALK_TOKEN not set")

def test_kakao_talk_note_round_trip():
    async def _run():
        a = KakaoTalkNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "kakao-talk-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("KAKAO_TALK_TOKEN"), reason="KAKAO_TALK_TOKEN not set")

def test_kakao_talk_note_health():
    async def _run():
        a = KakaoTalkNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
