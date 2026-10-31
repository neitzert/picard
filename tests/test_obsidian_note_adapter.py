"""Tests for the Obsidian note adapter (local filesystem)."""

from __future__ import annotations

import os
import tempfile
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.obsidian_note_adapter import ObsidianNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("OBSIDIAN_VAULT_PATH"), reason="OBSIDIAN_VAULT_PATH not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestObsidianNoteAdapter:
    async def test_profile(self):
        assert ObsidianNoteAdapter().profile().name == "obsidian-note"

    async def test_write_read(self, tmp_path):
        a = ObsidianNoteAdapter(vault_path=str(tmp_path))
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self, tmp_path):
        with pytest.raises(KeyError):
            await ObsidianNoteAdapter(vault_path=str(tmp_path)).read_chunk(
                StoredChunkRef(adapter_name="obsidian-note", location='{"path":"missing.md"}')
            )

    async def test_delete(self, tmp_path):
        a = ObsidianNoteAdapter(vault_path=str(tmp_path))
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list(self, tmp_path):
        a = ObsidianNoteAdapter(vault_path=str(tmp_path))
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self, tmp_path):
        assert await ObsidianNoteAdapter(vault_path=str(tmp_path)).health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = ObsidianNoteAdapter(vault_path=os.environ["OBSIDIAN_VAULT_PATH"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.delete_chunk(ref)
