"""Tests for the Datadog event adapter."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.datadog_event_adapter import DatadogEventAdapter

LIVE = pytest.mark.skipif(not os.getenv("DD_API_KEY"), reason="DD_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


def _mock_resp(status=202, json_data=None):
    resp = AsyncMock()
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    resp.status = status
    resp.json = AsyncMock(return_value=json_data or {"event": {"id": "42"}})
    resp.raise_for_status = AsyncMock()
    return resp


@pytest.mark.asyncio
class TestDatadogEventAdapter:
    async def test_profile(self):
        p = DatadogEventAdapter(api_key="k").profile()
        assert p.name == "datadog-event"

    async def test_write_caches(self):
        a = DatadogEventAdapter(api_key="k", app_key="a")
        session = AsyncMock()
        session.post = MagicMock(return_value=_mock_resp())
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = DatadogEventAdapter(api_key="k", app_key="a")
        resp = _mock_resp(status=200, json_data={"event": {"text": "api-content"}})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="datadog-event", location='{"event_id":"42"}'))
        assert result == "api-content"

    async def test_delete(self):
        a = DatadogEventAdapter()
        a._cache['{"event_id":"1"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="datadog-event", location='{"event_id":"1"}')) is True

    async def test_list(self):
        a = DatadogEventAdapter()
        a._cache['{"event_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = DatadogEventAdapter(api_key="k", app_key="a")
        resp = _mock_resp(status=200, json_data={"valid": True})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = DatadogEventAdapter(
            api_key=os.environ["DD_API_KEY"],
            app_key=os.environ.get("DD_APP_KEY", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
