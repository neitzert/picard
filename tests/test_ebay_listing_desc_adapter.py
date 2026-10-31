"""Tests for the eBay listing description adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.ebay_listing_desc_adapter import EbayListingDescAdapter

LIVE = pytest.mark.skipif(not os.getenv("EBAY_APP_ID"), reason="EBAY_APP_ID not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestEbayListingDescAdapter:
    async def test_profile(self):
        assert EbayListingDescAdapter().profile().name == "ebay-listing-desc"

    async def test_write_read(self):
        a = EbayListingDescAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await EbayListingDescAdapter().read_chunk(StoredChunkRef(adapter_name="ebay-listing-desc", location='{"item_id":"x"}'))

    async def test_delete(self):
        a = EbayListingDescAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = EbayListingDescAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = EbayListingDescAdapter(app_id="app", user_token="tok")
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
        a = EbayListingDescAdapter(
            app_id=os.environ["EBAY_APP_ID"],
            user_token=os.environ.get("EBAY_USER_TOKEN", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
