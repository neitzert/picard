import asyncio, os
import pytest
from picard.adapters.tex_comment_adapter import TexCommentAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("TEX_COMMENT_API_TOKEN"),
    reason="TEX_COMMENT_API_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("TEX_COMMENT_API_TOKEN"), reason="TEX_COMMENT_API_TOKEN not set")


def test_tex_comment_round_trip():
    async def _run():
        a = TexCommentAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "tex-comment"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("TEX_COMMENT_API_TOKEN"), reason="TEX_COMMENT_API_TOKEN not set")


def test_tex_comment_health():
    async def _run():
        a = TexCommentAdapter()
        assert await a.health_check()
    asyncio.run(_run())
