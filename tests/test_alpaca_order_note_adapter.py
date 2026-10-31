"""Tests for the Alpaca Markets order note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.alpaca_order_note_adapter import AlpacaOrderNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("ALPACA_API_KEY"), reason="ALPACA_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestAlpacaOrderNoteAdapter:
    async def test_profile(self):
        p = AlpacaOrderNoteAdapter(api_key="k", secret_key="s").profile()
        assert p.name == "alpaca-order-note"

    async def test_write_read(self):
        a = AlpacaOrderNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await AlpacaOrderNoteAdapter().read_chunk(StoredChunkRef(adapter_name="alpaca-order-note", location='{"order_id":"x"}'))

    async def test_delete(self):
        a = AlpacaOrderNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = AlpacaOrderNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = AlpacaOrderNoteAdapter(api_key="k", secret_key="s")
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
        a = AlpacaOrderNoteAdapter(
            api_key=os.environ["ALPACA_API_KEY"],
            secret_key=os.environ.get("ALPACA_SECRET_KEY", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
