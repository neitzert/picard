"""Tests for the BunnyCDN storage adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.bunnycdn_storage_adapter import BunnyCDNStorageAdapter

LIVE = pytest.mark.skipif(not os.getenv("BUNNY_API_KEY"), reason="BUNNY_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestBunnyCDNStorageAdapter:
    async def test_profile(self):
        p = BunnyCDNStorageAdapter(api_key="k", storage_zone="myz").profile()
        assert p.name == "bunnycdn-storage"

    async def test_write_read(self):
        a = BunnyCDNStorageAdapter(api_key="k", storage_zone="z")
        enc = _enc()
        upload_resp = AsyncMock()
        upload_resp.__aenter__ = AsyncMock(return_value=upload_resp)
        upload_resp.__aexit__ = AsyncMock(return_value=False)
        upload_resp.status = 201
        download_resp = AsyncMock()
        download_resp.__aenter__ = AsyncMock(return_value=download_resp)
        download_resp.__aexit__ = AsyncMock(return_value=False)
        download_resp.status = 200
        download_resp.read = AsyncMock(return_value=enc)
        session = AsyncMock()
        session.put = MagicMock(return_value=upload_resp)
        session.get = MagicMock(return_value=download_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = BunnyCDNStorageAdapter(api_key="k", storage_zone="z")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="bunnycdn-storage", location='{"path":"missing.bin"}'))

    async def test_health(self):
        a = BunnyCDNStorageAdapter(api_key="k", storage_zone="z")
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
        a = BunnyCDNStorageAdapter(
            api_key=os.environ["BUNNY_API_KEY"],
            storage_zone=os.environ.get("BUNNY_STORAGE_ZONE", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
