"""Tests for the Aave position note adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.aave_position_note_adapter import AavePositionNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("AAVE_LIVE"), reason="AAVE_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestAavePositionNoteAdapter:
    async def test_profile(self):
        assert AavePositionNoteAdapter().profile().name == "aave-position-note"

    async def test_write_read(self):
        a = AavePositionNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await AavePositionNoteAdapter().read_chunk(StoredChunkRef(adapter_name="aave-position-note", location='{"position_id":"0x0"}'))

    async def test_delete(self):
        a = AavePositionNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = AavePositionNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await AavePositionNoteAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = AavePositionNoteAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
