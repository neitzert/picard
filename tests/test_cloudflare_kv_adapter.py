"""Tests for the Cloudflare KV adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.cloudflare_kv_adapter import CloudflareKVAdapter

LIVE = pytest.mark.skipif(not os.getenv("CF_API_TOKEN"), reason="CF_API_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestCloudflareKVAdapter:
    async def test_profile(self):
        p = CloudflareKVAdapter(api_token="t", account_id="a", namespace_id="n").profile()
        assert p.name == "cloudflare-kv"

    async def test_write_read(self):
        a = CloudflareKVAdapter(api_token="t", account_id="a", namespace_id="n")
        enc = _enc()
        write_resp = AsyncMock()
        write_resp.__aenter__ = AsyncMock(return_value=write_resp)
        write_resp.__aexit__ = AsyncMock(return_value=False)
        write_resp.status = 200
        write_resp.raise_for_status = MagicMock()
        write_resp.json = AsyncMock(return_value={"success": True})
        read_resp = AsyncMock()
        read_resp.__aenter__ = AsyncMock(return_value=read_resp)
        read_resp.__aexit__ = AsyncMock(return_value=False)
        read_resp.status = 200
        read_resp.raise_for_status = MagicMock()
        read_resp.read = AsyncMock(return_value=enc.encode("utf-8"))
        session = AsyncMock()
        session.put = MagicMock(return_value=write_resp)
        session.get = MagicMock(return_value=read_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_miss(self):
        a = CloudflareKVAdapter(api_token="t", account_id="a", namespace_id="n")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(Exception):
            await a.read_chunk(StoredChunkRef(adapter_name="cloudflare-kv", location='{"key":"missing"}'))

    async def test_health(self):
        a = CloudflareKVAdapter(api_token="t", account_id="a", namespace_id="n")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"success": True})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = CloudflareKVAdapter(
            api_token=os.environ["CF_API_TOKEN"],
            account_id=os.environ.get("CF_ACCOUNT_ID", ""),
            namespace_id=os.environ.get("CF_KV_NAMESPACE_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
