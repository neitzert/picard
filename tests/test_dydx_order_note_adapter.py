"""Tests for the dYdX order note adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.dydx_order_note_adapter import DydxOrderNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("DYDX_LIVE"), reason="DYDX_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestDydxOrderNoteAdapter:
    async def test_profile(self):
        assert DydxOrderNoteAdapter().profile().name == "dydx-order-note"

    async def test_write_read(self):
        a = DydxOrderNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await DydxOrderNoteAdapter().read_chunk(StoredChunkRef(adapter_name="dydx-order-note", location='{"order_id":"x"}'))

    async def test_delete(self):
        a = DydxOrderNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = DydxOrderNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await DydxOrderNoteAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = DydxOrderNoteAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
