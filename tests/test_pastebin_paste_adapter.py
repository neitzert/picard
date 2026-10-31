"""Tests for the Pastebin paste adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.pastebin_paste_adapter import PastebinPasteAdapter

LIVE = pytest.mark.skipif(not os.getenv("PASTEBIN_API_DEV_KEY"), reason="PASTEBIN_API_DEV_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestPastebinPasteAdapter:
    async def test_profile(self):
        assert PastebinPasteAdapter().profile().name == "pastebin-paste"

    async def test_write_caches(self):
        a = PastebinPasteAdapter(api_dev_key="k")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.text = AsyncMock(return_value="https://pastebin.com/AbCdEf01")
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_url(self):
        a = PastebinPasteAdapter(api_dev_key="k")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.raise_for_status = MagicMock()
        resp.text = AsyncMock(return_value="raw-content")
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(
            adapter_name="pastebin-paste", location='{"paste_key": "AbCd"}'))
        assert result == "raw-content"

    async def test_list(self):
        a = PastebinPasteAdapter(api_dev_key="k")
        import json
        loc = json.dumps({"paste_key": "x1"})
        a._cache[loc] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = PastebinPasteAdapter(api_dev_key="k")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = PastebinPasteAdapter(api_dev_key=os.environ["PASTEBIN_API_DEV_KEY"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
