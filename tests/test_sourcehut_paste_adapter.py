"""Tests for the Sourcehut paste adapter."""

from __future__ import annotations

import json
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
        enc = _enc()
        post_resp = AsyncMock()
        post_resp.__aenter__ = AsyncMock(return_value=post_resp)
        post_resp.__aexit__ = AsyncMock(return_value=False)
        post_resp.status = 200
        post_resp.json = AsyncMock(return_value={"sha": "abc123def456"})
        get_resp = AsyncMock()
        get_resp.__aenter__ = AsyncMock(return_value=get_resp)
        get_resp.__aexit__ = AsyncMock(return_value=False)
        get_resp.raise_for_status = MagicMock()
        get_resp.text = AsyncMock(return_value=enc)
        session = AsyncMock()
        session.post = MagicMock(return_value=post_resp)
        session.get = MagicMock(return_value=get_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_from_api(self):
        a = SourcehutPasteAdapter(token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.raise_for_status = MagicMock()
        resp.text = AsyncMock(return_value="raw-paste")
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        loc = json.dumps({"sha": "abc123", "filename": "test.txt"})
        result = await a.read_chunk(StoredChunkRef(adapter_name="sourcehut-paste", location=loc))
        assert result == "raw-paste"

    async def test_list(self):
        a = SourcehutPasteAdapter(token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        chunks = await a.list_chunks("tgt")
        assert isinstance(chunks, list)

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
