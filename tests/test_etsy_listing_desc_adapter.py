"""Tests for the Etsy listing description adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.etsy_listing_desc_adapter import EtsyListingDescAdapter

LIVE = pytest.mark.skipif(not os.getenv("ETSY_API_KEY"), reason="ETSY_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestEtsyListingDescAdapter:
    async def test_profile(self):
        assert EtsyListingDescAdapter().profile().name == "etsy-listing-desc"

    async def test_write_read(self):
        a = EtsyListingDescAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await EtsyListingDescAdapter().read_chunk(StoredChunkRef(adapter_name="etsy-listing-desc", location='{"listing_id":"x"}'))

    async def test_delete(self):
        a = EtsyListingDescAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = EtsyListingDescAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        from unittest.mock import AsyncMock, MagicMock
        a = EtsyListingDescAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        mock_session = AsyncMock()
        mock_session.closed = False
        mock_session.get = MagicMock(return_value=resp)
        a._session = mock_session
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = EtsyListingDescAdapter(
            api_key=os.environ["ETSY_API_KEY"],
            access_token=os.environ.get("ETSY_ACCESS_TOKEN", ""),
            shop_id=os.environ.get("ETSY_SHOP_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
