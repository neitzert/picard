import asyncio, os
import pytest
from picard.adapters.hive_comment_adapter import HiveCommentAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HIVE_HOST"),
    reason="HIVE_HOST not set",
)


@pytest.mark.skipif(not os.getenv("HIVE_COMMENT_API_TOKEN"), reason="HIVE_COMMENT_API_TOKEN not set")

def test_hive_comment_round_trip():
    async def _run():
        a = HiveCommentAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hive-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HIVE_COMMENT_API_TOKEN"), reason="HIVE_COMMENT_API_TOKEN not set")

def test_hive_comment_health():
    async def _run():
        a = HiveCommentAdapter()
        assert await a.health_check()
    asyncio.run(_run())
