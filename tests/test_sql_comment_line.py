import asyncio, os
import pytest
from picard.adapters.sql_comment_line_adapter import SqlCommentLineAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SQL_COMMENT_LINE_API_TOKEN"),
    reason="SQL_COMMENT_LINE_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("SQL_COMMENT_LINE_API_TOKEN"), reason="SQL_COMMENT_LINE_API_TOKEN not set")

def test_sql_comment_line_round_trip():
    async def _run():
        a = SqlCommentLineAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "sql-comment-line"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("SQL_COMMENT_LINE_API_TOKEN"), reason="SQL_COMMENT_LINE_API_TOKEN not set")

def test_sql_comment_line_health():
    async def _run():
        a = SqlCommentLineAdapter()
        assert await a.health_check()
    asyncio.run(_run())
