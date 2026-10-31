"""Tests for the Wix CMS item adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.wix_cms_item_adapter import WixCmsItemAdapter

LIVE = pytest.mark.skipif(not os.getenv("WIX_API_KEY"), reason="WIX_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestWixCmsItemAdapter:
    async def test_profile(self):
        assert WixCmsItemAdapter().profile().name == "wix-cms-item"

    async def test_write_read(self):
        a = WixCmsItemAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await WixCmsItemAdapter().read_chunk(StoredChunkRef(adapter_name="wix-cms-item", location='{"item_id":"x"}'))

    async def test_delete(self):
        from unittest.mock import AsyncMock, MagicMock
        a = WixCmsItemAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"dataItem": {"id": "test-id"}})
        del_resp = AsyncMock()
        del_resp.__aenter__ = AsyncMock(return_value=del_resp)
        del_resp.__aexit__ = AsyncMock(return_value=False)
        del_resp.status = 200
        sess = AsyncMock()
        sess.closed = False
        sess.post = MagicMock(return_value=resp)
        sess.delete = MagicMock(return_value=del_resp)
        a._get_session = AsyncMock(return_value=sess)
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = WixCmsItemAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = WixCmsItemAdapter(api_key="k", site_id="s")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 401
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = WixCmsItemAdapter(
            api_key=os.environ["WIX_API_KEY"],
            site_id=os.environ.get("WIX_SITE_ID", ""),
            collection_id=os.environ.get("WIX_COLLECTION_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
