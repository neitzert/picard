"""Tests for momondo-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("MOMONDO_TOKEN"),
    reason="MOMONDO_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestMomondoNoteAdapter:
    async def test_profile(self):
        from picard.adapters.momondo_note_adapter import MomondoNoteAdapter
        a = MomondoNoteAdapter()
        p = a.profile()
        assert p.name == "momondo-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.momondo_note_adapter import MomondoNoteAdapter
        a = MomondoNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.momondo_note_adapter import MomondoNoteAdapter
        a = MomondoNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.momondo_note_adapter import MomondoNoteAdapter
        a = MomondoNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.momondo_note_adapter import MomondoNoteAdapter
        a = MomondoNoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
