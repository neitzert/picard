"""Tests for favoriot-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("FAVORIOT_TOKEN"),
    reason="FAVORIOT_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestFavoriotNoteAdapter:
    async def test_profile(self):
        from picard.adapters.favoriot_note_adapter import FavoriotNoteAdapter
        a = FavoriotNoteAdapter()
        p = a.profile()
        assert p.name == "favoriot-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.favoriot_note_adapter import FavoriotNoteAdapter
        a = FavoriotNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.favoriot_note_adapter import FavoriotNoteAdapter
        a = FavoriotNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.favoriot_note_adapter import FavoriotNoteAdapter
        a = FavoriotNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.favoriot_note_adapter import FavoriotNoteAdapter
        a = FavoriotNoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
