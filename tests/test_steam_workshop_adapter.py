"""Tests for the Steam Workshop adapter -- mocked, no Steam API needed."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.steam_workshop_adapter import SteamWorkshopAdapter


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSteamWorkshopAdapter:
    async def test_profile(self):
        a = SteamWorkshopAdapter(api_key="k", app_id=12345)
        p = a.profile()
        assert p.name == "steam-workshop"
        assert p.max_chunk_bytes > 0

    async def test_write_caches(self):
        a = SteamWorkshopAdapter(api_key="k", app_id=12345)
        mock_resp = AsyncMock()
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)
        mock_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=mock_resp)
        with patch.object(a, "_get_session", new=AsyncMock(return_value=session)):
            ref = await a.write_chunk(_enc())
        assert ref.adapter_name == "steam-workshop"
        assert ref.location in a._cache

    async def test_read_from_cache(self):
        a = SteamWorkshopAdapter()
        mock_resp = AsyncMock()
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)
        mock_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=mock_resp)
        enc = _enc()
        with patch.object(a, "_get_session", new=AsyncMock(return_value=session)):
            ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss_raises(self):
        a = SteamWorkshopAdapter()
        ref = StoredChunkRef(adapter_name="steam-workshop", location='{"item_id": "missing"}')
        with pytest.raises(KeyError):
            await a.read_chunk(ref)

    async def test_delete(self):
        a = SteamWorkshopAdapter()
        mock_resp = AsyncMock()
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)
        mock_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=mock_resp)
        with patch.object(a, "_get_session", new=AsyncMock(return_value=session)):
            ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = SteamWorkshopAdapter()
        mock_resp = AsyncMock()
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)
        mock_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=mock_resp)
        enc = _enc("find-me")
        with patch.object(a, "_get_session", new=AsyncMock(return_value=session)):
            await a.write_chunk(enc)
        refs = await a.list_chunks("find-me")
        assert len(refs) == 1

    async def test_health_check(self):
        a = SteamWorkshopAdapter()
        mock_resp = AsyncMock()
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)
        mock_resp.status = 200
        session = AsyncMock()
        session.get = MagicMock(return_value=mock_resp)
        with patch.object(a, "_get_session", new=AsyncMock(return_value=session)):
            result = await a.health_check()
        assert result is True
