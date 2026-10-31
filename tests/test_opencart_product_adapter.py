"""Tests for the OpenCart product description adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.opencart_product_adapter import OpenCartProductAdapter

LIVE = pytest.mark.skipif(not os.getenv("OPENCART_API_KEY"), reason="OPENCART_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestOpenCartProductAdapter:
    async def test_profile(self):
        assert OpenCartProductAdapter().profile().name == "opencart-product"

    async def test_write_read(self):
        a = OpenCartProductAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await OpenCartProductAdapter().read_chunk(StoredChunkRef(adapter_name="opencart-product", location='{"product_id":"x"}'))

    async def test_delete(self):
        a = OpenCartProductAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = OpenCartProductAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await OpenCartProductAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = OpenCartProductAdapter(
            base_url=os.environ.get("OPENCART_BASE_URL", ""),
            api_key=os.environ["OPENCART_API_KEY"],
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
