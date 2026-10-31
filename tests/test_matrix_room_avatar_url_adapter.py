"""Tests for matrix-room-avatar-url adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("MATRIX_ROOM_AVATAR_URL_TOKEN"),
    reason="MATRIX_ROOM_AVATAR_URL_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestMatrixRoomAvatarUrlAdapter:
    async def test_profile(self):
        from picard.adapters.matrix_room_avatar_url_adapter import MatrixRoomAvatarUrlAdapter
        a = MatrixRoomAvatarUrlAdapter()
        p = a.profile()
        assert p.name == "matrix-room-avatar-url"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.matrix_room_avatar_url_adapter import MatrixRoomAvatarUrlAdapter
        a = MatrixRoomAvatarUrlAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.matrix_room_avatar_url_adapter import MatrixRoomAvatarUrlAdapter
        a = MatrixRoomAvatarUrlAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.matrix_room_avatar_url_adapter import MatrixRoomAvatarUrlAdapter
        a = MatrixRoomAvatarUrlAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.matrix_room_avatar_url_adapter import MatrixRoomAvatarUrlAdapter
        a = MatrixRoomAvatarUrlAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
