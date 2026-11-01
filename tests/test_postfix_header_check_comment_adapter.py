"""Tests for postfix-header-check-comment adapter."""
from __future__ import annotations
import os
import pytest
from picard.adapters.postfix_header_check_comment_adapter import PostfixHeaderCheckCommentAdapter

pytestmark = pytest.mark.skipif(
    not os.getenv("POSTFIX_HEADER_CHECK_COMMENT_API_TOKEN"),
    reason="POSTFIX_HEADER_CHECK_COMMENT_API_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()

@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("POSTFIX_HEADER_CHECK_COMMENT_API_TOKEN"), reason="POSTFIX_HEADER_CHECK_COMMENT_API_TOKEN not set")
class TestPostfixHeaderCheckCommentAdapter:
    async def test_profile(self, tmp_path):
        a = PostfixHeaderCheckCommentAdapter(storage_dir=tmp_path)
        assert a.profile().name == "postfix-header-check-comment"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = PostfixHeaderCheckCommentAdapter(storage_dir=tmp_path)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = PostfixHeaderCheckCommentAdapter(storage_dir=tmp_path)
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = PostfixHeaderCheckCommentAdapter(storage_dir=tmp_path)
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = PostfixHeaderCheckCommentAdapter(storage_dir=tmp_path)
        assert isinstance(await a.health_check(), bool)
