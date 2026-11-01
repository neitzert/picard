import asyncio, os
import pytest
from picard.adapters.naver_note_adapter import NaverNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("NAVER_TOKEN"),
    reason="NAVER_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("NAVER_TOKEN"), reason="NAVER_TOKEN not set")


def test_naver_note_round_trip():
    async def _run():
        a = NaverNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "naver-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("NAVER_TOKEN"), reason="NAVER_TOKEN not set")


def test_naver_note_health():
    async def _run():
        a = NaverNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
