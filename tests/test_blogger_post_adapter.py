"""Tests for blogger-post adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from picard.adapters.blogger_post_adapter import BloggerPostAdapter
from picard.adapters.base import StoredChunkRef

BLOGGER_TOKEN = os.getenv("BLOGGER_ACCESS_TOKEN", "")
BLOGGER_BLOG_ID = os.getenv("BLOGGER_BLOG_ID", "")
LIVE = pytest.mark.skipif(
    not (BLOGGER_TOKEN and BLOGGER_BLOG_ID),
    reason="BLOGGER_ACCESS_TOKEN or BLOGGER_BLOG_ID not set"
)
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return BloggerPostAdapter(access_token="fake_tok", blog_id="123456")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "blogger-post"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"id": "post_abc"})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = await adapter.write_chunk(CHUNK)
    assert json.loads(ref.location)["post_id"] == "post_abc"


@pytest.mark.asyncio
async def test_read_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"content": CHUNK})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.get = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = StoredChunkRef(adapter_name="blogger-post", location=json.dumps({"post_id": "post_abc"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    a = BloggerPostAdapter(access_token=BLOGGER_TOKEN, blog_id=BLOGGER_BLOG_ID)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
