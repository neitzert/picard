"""Tests for the OpsGenie adapter."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.opsgenie_adapter import OpsGenieAdapter


@pytest.fixture
def adapter():
    return OpsGenieAdapter("og-api-key-123")


def _mock_response(status=200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    return resp


def _mock_resolve_resp(request_id="req-abc-123"):
    return _mock_response(200, {"data": {"alertId": request_id}})


def _mock_session(post_resp, get_resp=None):
    session = AsyncMock()
    session.closed = False
    session.post = MagicMock(return_value=post_resp)
    session.get = MagicMock(return_value=get_resp if get_resp is not None else post_resp)
    session.put = MagicMock(return_value=_mock_response(200))
    session.delete = MagicMock(return_value=_mock_response(200))
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestProfile:
    def test_name(self, adapter):
        assert adapter.profile().name == "opsgenie"

    def test_persistent(self, adapter):
        assert adapter.profile().persistent is True

    def test_max_chunk(self, adapter):
        assert adapter.profile().max_chunk_bytes == 8000

    def test_rate_limit(self, adapter):
        assert adapter.profile().rate_limit_per_min == 60


@pytest.mark.asyncio
class TestWrite:
    async def test_write_returns_ref(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-abc-123"})
        get_resp = _mock_resolve_resp("req-abc-123")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        ref = await adapter.write_chunk("opsgenie alert data")
        assert ref.adapter_name == "opsgenie"
        assert "opsgenie://alerts/req-abc-123" == ref.location

    async def test_write_caches(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-abc-456"})
        get_resp = _mock_resolve_resp("req-abc-456")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        ref = await adapter.write_chunk("cached og data")
        assert await adapter.read_chunk(ref) == "cached og data"


@pytest.mark.asyncio
class TestRead:
    async def test_read_from_cache(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-r1"})
        get_resp = _mock_resolve_resp("req-r1")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        ref = await adapter.write_chunk("hello og")
        assert await adapter.read_chunk(ref) == "hello og"

    async def test_read_uncached_raises(self, adapter):
        ref = StoredChunkRef(adapter_name="opsgenie", location="opsgenie://alerts/nope")
        err_resp = _mock_response(404)
        err_resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        session = _mock_session(_mock_response(200), err_resp)
        adapter._session = session
        with pytest.raises((KeyError, Exception)):
            await adapter.read_chunk(ref)


@pytest.mark.asyncio
class TestDelete:
    async def test_delete_cached(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-del"})
        get_resp = _mock_resolve_resp("req-del")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        ref = await adapter.write_chunk("del")
        assert await adapter.delete_chunk(ref) is True

    async def test_delete_uncached(self, adapter):
        ref = StoredChunkRef(adapter_name="opsgenie", location="opsgenie://alerts/nope")
        assert await adapter.delete_chunk(ref) is False


@pytest.mark.asyncio
class TestListChunks:
    async def test_list_empty(self, adapter):
        chunks = await adapter.list_chunks("manifest-1")
        assert len(chunks) == 0

    async def test_list_after_write(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-list"})
        get_resp = _mock_resolve_resp("req-list")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        chunk = "PCHK:2:manifest-1:0:0:1:dGVzdA=="
        await adapter.write_chunk(chunk)
        chunks = await adapter.list_chunks("manifest-1")
        assert len(chunks) == 1


@pytest.mark.asyncio
class TestHealth:
    async def test_health_ok(self, adapter):
        resp = _mock_response(200)
        session = _mock_session(resp)

        with patch("aiohttp.ClientSession", return_value=session):
            assert await adapter.health_check() is True

    async def test_health_fail(self, adapter):
        with patch("aiohttp.ClientSession", side_effect=Exception("fail")):
            assert await adapter.health_check() is False


@pytest.mark.asyncio
class TestCapacity:
    async def test_empty(self, adapter):
        cap = await adapter.capacity()
        assert cap["chunk_count"] == 0
        assert cap["used_bytes"] == 0

    async def test_after_write(self, adapter):
        post_resp = _mock_response(202, {"requestId": "req-cap"})
        get_resp = _mock_resolve_resp("req-cap")
        session = _mock_session(post_resp, get_resp)
        adapter._session = session
        await adapter.write_chunk("data")
        cap = await adapter.capacity()
        assert cap["chunk_count"] == 1
        assert cap["used_bytes"] > 0
