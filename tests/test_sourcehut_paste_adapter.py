"""Tests for the Sourcehut paste adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.sourcehut_paste_adapter import SourcehutPasteAdapter

LIVE = pytest.mark.skipif(not os.getenv("SOURCEHUT_TOKEN"), reason="SOURCEHUT_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSourcehutPasteAdapter:
    async def test_profile(self):
        assert SourcehutPasteAdapter().profile().name == "sourcehut-paste"

    async def test_write_caches(self):
        a = SourcehutPasteAdapter(token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 201
        resp.json = AsyncMock(return_value={"sha": "abc123def456"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = SourcehutPasteAdapter(token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.text = AsyncMock(return_value="raw-paste")
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="sourcehut-paste", location='{"sha":"abc123"}'))
        assert result == "raw-paste"

    async def test_list(self):
        a = SourcehutPasteAdapter()
        a._cache['{"sha":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = SourcehutPasteAdapter(token="t")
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
        a = SourcehutPasteAdapter(token=os.environ["SOURCEHUT_TOKEN"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
