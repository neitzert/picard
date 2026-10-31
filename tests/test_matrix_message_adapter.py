"""Tests for the Matrix message adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.matrix_message_adapter import MatrixMessageAdapter

LIVE = pytest.mark.skipif(not os.getenv("MATRIX_ACCESS_TOKEN"), reason="MATRIX_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestMatrixMessageAdapter:
    async def test_profile(self):
        assert MatrixMessageAdapter().profile().name == "matrix-message"

    async def test_write_caches(self):
        a = MatrixMessageAdapter(homeserver="https://matrix.example.com", access_token="t", room_id="!r:matrix.example.com")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"event_id": "$ev1"})
        session = AsyncMock()
        session.put = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = MatrixMessageAdapter(homeserver="https://matrix.example.com", access_token="t", room_id="!r:matrix.example.com")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"content": {"body": "api-body"}})
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="matrix-message", location='{"event_id":"$ev1"}'))
        assert result == "api-body"

    async def test_list(self):
        a = MatrixMessageAdapter()
        a._cache['{"event_id":"$1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = MatrixMessageAdapter(homeserver="https://matrix.example.com", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"user_id": "@bot:matrix.example.com"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = MatrixMessageAdapter(
            homeserver=os.environ.get("MATRIX_HOMESERVER", "https://matrix.org"),
            access_token=os.environ["MATRIX_ACCESS_TOKEN"],
            room_id=os.environ.get("MATRIX_ROOM_ID", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
