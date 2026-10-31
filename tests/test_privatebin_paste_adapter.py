"""Tests for the PrivateBin paste adapter."""

from __future__ import annotations

import base64
import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.privatebin_paste_adapter import PrivateBinPasteAdapter

LIVE = pytest.mark.skipif(not os.getenv("PRIVATEBIN_LIVE"), reason="PRIVATEBIN_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestPrivateBinPasteAdapter:
    async def test_profile(self):
        assert PrivateBinPasteAdapter().profile().name == "privatebin-paste"

    async def test_write_caches(self):
        a = PrivateBinPasteAdapter()
        enc = _enc()
        post_resp = AsyncMock()
        post_resp.__aenter__ = AsyncMock(return_value=post_resp)
        post_resp.__aexit__ = AsyncMock(return_value=False)
        post_resp.status = 200
        post_resp.json = AsyncMock(return_value={"status": 0, "id": "abc123"})
        get_resp = AsyncMock()
        get_resp.__aenter__ = AsyncMock(return_value=get_resp)
        get_resp.__aexit__ = AsyncMock(return_value=False)
        get_resp.raise_for_status = MagicMock()
        get_resp.json = AsyncMock(return_value={
            "status": 0,
            "ct": base64.b64encode(enc.encode("utf-8")).decode(),
        })
        session = AsyncMock()
        session.post = MagicMock(return_value=post_resp)
        session.get = MagicMock(return_value=get_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_from_api(self):
        a = PrivateBinPasteAdapter()
        enc = _enc()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.raise_for_status = MagicMock()
        resp.json = AsyncMock(return_value={
            "status": 0,
            "ct": base64.b64encode(enc.encode("utf-8")).decode(),
        })
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(
            adapter_name="privatebin-paste",
            location='{"paste_id": "abc123", "base_url": "https://privatebin.net"}'))
        assert result == enc

    async def test_list(self):
        a = PrivateBinPasteAdapter()
        chunks = await a.list_chunks("tgt")
        assert isinstance(chunks, list)

    async def test_health(self):
        a = PrivateBinPasteAdapter()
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
        a = PrivateBinPasteAdapter(base_url=os.environ.get("PRIVATEBIN_URL", "https://privatebin.net"))
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
