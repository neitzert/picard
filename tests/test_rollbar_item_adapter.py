"""Tests for the Rollbar item note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.rollbar_item_adapter import RollbarItemAdapter

LIVE = pytest.mark.skipif(not os.getenv("ROLLBAR_ACCESS_TOKEN"), reason="ROLLBAR_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestRollbarItemAdapter:
    async def test_profile(self):
        assert RollbarItemAdapter().profile().name == "rollbar-item"

    async def test_write_read(self):
        a = RollbarItemAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await RollbarItemAdapter().read_chunk(StoredChunkRef(adapter_name="rollbar-item", location='{"item_id":"x"}'))

    async def test_delete(self):
        a = RollbarItemAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = RollbarItemAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = RollbarItemAdapter(access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 401
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = RollbarItemAdapter(access_token=os.environ["ROLLBAR_ACCESS_TOKEN"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
