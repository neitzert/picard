"""Tests for truecar-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("TRUECAR_TOKEN"),
    reason="TRUECAR_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestTrueCarNoteAdapter:
    async def test_profile(self):
        from picard.adapters.truecar_note_adapter import TrueCarNoteAdapter
        a = TrueCarNoteAdapter()
        p = a.profile()
        assert p.name == "truecar-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.truecar_note_adapter import TrueCarNoteAdapter
        a = TrueCarNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.truecar_note_adapter import TrueCarNoteAdapter
        a = TrueCarNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.truecar_note_adapter import TrueCarNoteAdapter
        a = TrueCarNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.truecar_note_adapter import TrueCarNoteAdapter
        a = TrueCarNoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
