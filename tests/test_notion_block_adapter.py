"""Tests for the Notion block adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.notion_block_adapter import NotionBlockAdapter

LIVE = pytest.mark.skipif(not os.getenv("NOTION_API_KEY"), reason="NOTION_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestNotionBlockAdapter:
    async def test_profile(self):
        assert NotionBlockAdapter().profile().name == "notion-block"

    async def test_write_caches(self):
        a = NotionBlockAdapter(api_key="k", page_id="page1")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"results": [{"id": "blk1", "paragraph": {"rich_text": []}}]})
        session = AsyncMock()
        session.patch = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = NotionBlockAdapter(api_key="k")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"paragraph": {"rich_text": [{"plain_text": "api-text"}]}})
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="notion-block", location='{"block_id":"blk1"}'))
        assert result == "api-text"

    async def test_list(self):
        a = NotionBlockAdapter()
        a._cache['{"block_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = NotionBlockAdapter(api_key="k")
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
        a = NotionBlockAdapter(
            api_key=os.environ["NOTION_API_KEY"],
            page_id=os.environ.get("NOTION_PAGE_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
