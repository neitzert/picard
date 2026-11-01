import asyncio, os
import pytest
from picard.adapters.mariadb_comment_adapter import MariadbCommentAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MARIADB_COMMENT_API_TOKEN"),
    reason="MARIADB_COMMENT_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("MARIADB_COMMENT_API_TOKEN"), reason="MARIADB_COMMENT_API_TOKEN not set")


def test_mariadb_comment_round_trip():
    async def _run():
        a = MariadbCommentAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mariadb-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("MARIADB_COMMENT_API_TOKEN"), reason="MARIADB_COMMENT_API_TOKEN not set")


def test_mariadb_comment_health():
    async def _run():
        a = MariadbCommentAdapter()
        assert await a.health_check()
    asyncio.run(_run())
