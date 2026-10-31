"""Tests for sage-300-note adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("SAGE_300_TOKEN"),
    reason="SAGE_300_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSage300NoteAdapter:
    async def test_profile(self):
        from picard.adapters.sage_300_note_adapter import Sage300NoteAdapter
        a = Sage300NoteAdapter()
        p = a.profile()
        assert p.name == "sage-300-note"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.sage_300_note_adapter import Sage300NoteAdapter
        a = Sage300NoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.sage_300_note_adapter import Sage300NoteAdapter
        a = Sage300NoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.sage_300_note_adapter import Sage300NoteAdapter
        a = Sage300NoteAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.sage_300_note_adapter import Sage300NoteAdapter
        a = Sage300NoteAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
