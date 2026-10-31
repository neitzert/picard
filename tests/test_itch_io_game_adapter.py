"""Tests for the itch.io game adapter."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.itch_io_game_adapter import ItchIoGameAdapter

LIVE = pytest.mark.skipif(not os.getenv("ITCHIO_API_KEY"), reason="ITCHIO_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def _mock_session(status=200, json_data=None):
    mock_resp = AsyncMock()
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_resp.status = status
    mock_resp.json = AsyncMock(return_value=json_data or {"game": {"id": 999}})
    session = AsyncMock()
    session.post = MagicMock(return_value=mock_resp)
    session.get = MagicMock(return_value=mock_resp)
    return session


@pytest.mark.asyncio
class TestItchIoGameAdapter:
    async def test_profile(self):
        a = ItchIoGameAdapter(api_key="k")
        p = a.profile()
        assert p.name == "itchio-game"

    async def test_write_caches(self):
        a = ItchIoGameAdapter(api_key="k")
        enc = _enc()
        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(a, "_get_session", AsyncMock(return_value=_mock_session()))
            ref = await a.write_chunk(enc)
        assert ref.adapter_name == "itchio-game"
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = ItchIoGameAdapter()
        with pytest.raises(Exception):
            r = StoredChunkRef(adapter_name="itchio-game", location='{"game_id":"x"}')
            from unittest.mock import MagicMock
            session = _mock_session(status=404, json_data={"game": {}})
            session.get.return_value.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
            a._get_session = AsyncMock(return_value=session)
            await a.read_chunk(r)

    async def test_delete(self):
        a = ItchIoGameAdapter()
        a._cache['{"game_id":"abc"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="itchio-game", location='{"game_id":"abc"}')) is True

    async def test_list(self):
        a = ItchIoGameAdapter()
        a._cache['{"game_id":"1"}'] = _enc("tgt")
        refs = await a.list_chunks("tgt")
        assert len(refs) == 1

    async def test_health(self):
        a = ItchIoGameAdapter(api_key="k")
        session = _mock_session(status=200, json_data={})
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = ItchIoGameAdapter(api_key=os.environ["ITCHIO_API_KEY"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
