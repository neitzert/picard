import asyncio, os
import pytest
from picard.adapters.blade_comment_adapter import BladeCommentAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("BLADE_COMMENT_API_TOKEN"),
    reason="BLADE_COMMENT_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("BLADE_COMMENT_API_TOKEN"), reason="BLADE_COMMENT_API_TOKEN not set")

def test_blade_comment_round_trip():
    async def _run():
        a = BladeCommentAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "blade-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("BLADE_COMMENT_API_TOKEN"), reason="BLADE_COMMENT_API_TOKEN not set")

def test_blade_comment_health():
    async def _run():
        a = BladeCommentAdapter()
        assert await a.health_check()
    asyncio.run(_run())
