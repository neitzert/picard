"""Tests for devto-post adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from picard.adapters.dev_to_post_adapter import DevToPostAdapter
from picard.adapters.base import StoredChunkRef

DEVTO_KEY = os.getenv("DEVTO_API_KEY", "")
LIVE = pytest.mark.skipif(not DEVTO_KEY, reason="DEVTO_API_KEY not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return DevToPostAdapter(api_key="fake_key")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "devto-post"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"id": 555})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = await adapter.write_chunk(CHUNK)
    assert json.loads(ref.location)["article_id"] == 555


@pytest.mark.asyncio
async def test_read_chunk(adapter):
    mock_list_resp = MagicMock()
    mock_list_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value=[{"id": 555, "body_markdown": CHUNK}])))
    mock_list_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.get = MagicMock(return_value=mock_list_resp)
    adapter._session = mock_sess
    ref = StoredChunkRef(adapter_name="devto-post", location=json.dumps({"article_id": 555}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_health_check_fail(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(status=401))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.get = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    result = await adapter.health_check()
    assert result is False


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    a = DevToPostAdapter(api_key=DEVTO_KEY)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
