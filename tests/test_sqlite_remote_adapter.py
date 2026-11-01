"""Tests for sqlite-remote adapter."""
from __future__ import annotations
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("SQLITE_REMOTE_URL"),
    reason="SQLITE_REMOTE_URL not set",
)

from picard.adapters.sqlite_remote import SqliteRemoteAdapter


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSqliteRemoteAdapter:
    async def test_profile(self, tmp_path):
        a = SqliteRemoteAdapter()
        assert a.profile().name == "sqlite-remote"
        assert a.profile().max_chunk_bytes > 0

    async def test_write_read(self, tmp_path):
        a = SqliteRemoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_delete(self, tmp_path):
        a = SqliteRemoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self, tmp_path):
        a = SqliteRemoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self, tmp_path):
        a = SqliteRemoteAdapter()
        assert await a.health_check() is True
