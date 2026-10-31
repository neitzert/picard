"""Tests for diaspora-post adapter."""

from __future__ import annotations

import os

import pytest

from picard.adapters.diaspora_post_adapter import DiasporaPostAdapter
from picard.adapters.base import StoredChunkRef

LIVE = pytest.mark.skipif(
    not os.getenv("DIASPORA_TOKEN"),
    reason="DIASPORA_TOKEN not set",
)


def _adapter() -> DiasporaPostAdapter:
    return DiasporaPostAdapter()


@pytest.mark.asyncio
class TestDiasporaPostAdapter:
    async def test_profile(self):
        a = _adapter()
        p = a.profile()
        assert p.name == "diaspora-post"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        a = _adapter()
        chunk = "PCHK:2:manifest1:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "diaspora-post"
        result = await a.read_chunk(ref)
        assert result == chunk

    async def test_delete_chunk(self):
        a = _adapter()
        chunk = "PCHK:2:manifest2:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list_chunks(self):
        a = _adapter()
        chunk = "PCHK:2:mymanifest:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        refs = await a.list_chunks("mymanifest")
        assert ref in refs

    async def test_health_check(self):
        from unittest.mock import AsyncMock, MagicMock
        a = _adapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        mock_session = AsyncMock()
        mock_session.closed = False
        mock_session.get = MagicMock(return_value=resp)
        a._session = mock_session
        assert await a.health_check() is True

    async def test_read_missing(self):
        a = _adapter()
        ref = StoredChunkRef(adapter_name="diaspora-post", location='{"id": "nonexistent"}')
        with pytest.raises(KeyError):
            await a.read_chunk(ref)

    @LIVE
    async def test_live_roundtrip(self):
        a = DiasporaPostAdapter()
        chunk = "PCHK:2:live_test:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "diaspora-post"
        result = await a.read_chunk(ref)
        assert result == chunk
