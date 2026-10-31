"""Tests for the Shopify product description adapter."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.shopify_product_desc_adapter import ShopifyProductDescAdapter

LIVE = pytest.mark.skipif(not os.getenv("SHOPIFY_ACCESS_TOKEN"), reason="SHOPIFY_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestShopifyProductDescAdapter:
    async def test_profile(self):
        assert ShopifyProductDescAdapter().profile().name == "shopify-product-desc"

    async def test_write_caches(self):
        a = ShopifyProductDescAdapter(store_domain="myshop.myshopify.com", access_token="t")
        enc = _enc()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"product": {"id": 1, "body_html": enc}})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = ShopifyProductDescAdapter(store_domain="myshop.myshopify.com", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.raise_for_status = MagicMock()
        resp.json = AsyncMock(return_value={"product": {"body_html": "api-html"}})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        loc = json.dumps({"product_id": "1"})
        result = await a.read_chunk(StoredChunkRef(adapter_name="shopify-product-desc", location=loc))
        assert result == "api-html"

    async def test_list(self):
        a = ShopifyProductDescAdapter(store_domain="myshop.myshopify.com", access_token="t")
        loc = json.dumps({"product_id": "1"})
        a._cache[loc] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = ShopifyProductDescAdapter(store_domain="myshop.myshopify.com", access_token="t")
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
        a = ShopifyProductDescAdapter(
            store_domain=os.environ.get("SHOPIFY_STORE_DOMAIN", ""),
            access_token=os.environ["SHOPIFY_ACCESS_TOKEN"],
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
