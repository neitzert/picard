"""Tests for the Upstash Redis adapter -- mocked REST API, no account required."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.upstash_redis_adapter import UpstashRedisAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"upstash-payload",
    ).encode()


def _mock_session(result=None):
    session = AsyncMock()
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"result": result}
    session.post.return_value = resp
    return session


@pytest.mark.asyncio
class TestUpstashRedisAdapter:
    def _make(self, **kw):
        return UpstashRedisAdapter(
            rest_url="https://fake.upstash.io",
            rest_token="tk_test",
            **kw,
        )

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "upstash-redis"
        assert p.persistent is True
        assert p.ttl_seconds is None

    async def test_key_format(self):
        a = self._make(prefix="pf")
        assert a._key("m1", 2, 3) == "pf:m1:b2:c3"

    async def test_write_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._session = _mock_session("OK")
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "upstash-redis"
        assert "mtest" in ref.location

    async def test_read_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._session = _mock_session(enc)
        ref = StoredChunkRef(adapter_name="upstash-redis", location="picard:mtest:b0:c0")
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make()
        a._session = _mock_session(None)
        ref = StoredChunkRef(adapter_name="upstash-redis", location="picard:nope:b0:c0")
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_delete_chunk(self):
        a = self._make()
        a._session = _mock_session(1)
        ref = StoredChunkRef(adapter_name="upstash-redis", location="picard:m1:b0:c0")
        assert await a.delete_chunk(ref)

    async def test_health_check_ok(self):
        a = self._make()
        a._session = _mock_session("PONG")
        assert await a.health_check()

    async def test_health_check_fail(self):
        a = self._make()
        a._session = _mock_session("ERR")
        assert not await a.health_check()
