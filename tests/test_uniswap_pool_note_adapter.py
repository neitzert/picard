"""Tests for the Uniswap pool note adapter (in-process)."""

from __future__ import annotations

import os
import json
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.uniswap_pool_note_adapter import UniswapPoolNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("UNISWAP_LIVE"), reason="UNISWAP_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestUniswapPoolNoteAdapter:
    async def test_profile(self):
        assert UniswapPoolNoteAdapter().profile().name == "uniswap-pool-note"

    async def test_write_read(self):
        a = UniswapPoolNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_pool_id_is_hex(self):
        a = UniswapPoolNoteAdapter()
        ref = await a.write_chunk(_enc())
        pool_id = json.loads(ref.location)["pool_id"]
        assert pool_id.startswith("0x")

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await UniswapPoolNoteAdapter().read_chunk(StoredChunkRef(adapter_name="uniswap-pool-note", location='{"pool_id":"0x0"}'))

    async def test_delete(self):
        a = UniswapPoolNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = UniswapPoolNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await UniswapPoolNoteAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = UniswapPoolNoteAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
