"""Tests for the Roam Research page adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.roam_page_adapter import RoamPageAdapter

LIVE = pytest.mark.skipif(not os.getenv("ROAM_LIVE"), reason="ROAM_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestRoamPageAdapter:
    async def test_profile(self):
        assert RoamPageAdapter().profile().name == "roam-page"

    async def test_write_read(self):
        a = RoamPageAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await RoamPageAdapter().read_chunk(StoredChunkRef(adapter_name="roam-page", location='{"uid":"x"}'))

    async def test_delete(self):
        a = RoamPageAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = RoamPageAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        from unittest.mock import AsyncMock, MagicMock
        a = RoamPageAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        sess = AsyncMock()
        sess.closed = False
        sess.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=sess)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = RoamPageAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
