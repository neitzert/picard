import asyncio, os
import pytest
from picard.adapters.cql_comment_adapter import CqlCommentAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("CQL_COMMENT_API_TOKEN"),
    reason="CQL_COMMENT_API_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("CQL_COMMENT_API_TOKEN"), reason="CQL_COMMENT_API_TOKEN not set")

def test_cql_comment_round_trip():
    async def _run():
        a = CqlCommentAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "cql-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("CQL_COMMENT_API_TOKEN"), reason="CQL_COMMENT_API_TOKEN not set")

def test_cql_comment_health():
    async def _run():
        a = CqlCommentAdapter()
        assert await a.health_check()
    asyncio.run(_run())
