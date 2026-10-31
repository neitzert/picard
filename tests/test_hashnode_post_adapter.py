"""Tests for hashnode-post adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from picard.adapters.hashnode_post_adapter import HashnodePostAdapter
from picard.adapters.base import StoredChunkRef

HN_TOKEN = os.getenv("HASHNODE_ACCESS_TOKEN", "")
HN_PUB = os.getenv("HASHNODE_PUBLICATION_ID", "")
LIVE = pytest.mark.skipif(
    not (HN_TOKEN and HN_PUB),
    reason="HASHNODE_ACCESS_TOKEN or HASHNODE_PUBLICATION_ID not set"
)
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return HashnodePostAdapter(access_token="fake_tok", publication_id="pub123")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "hashnode-post"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"data": {"createDraft": {"draft": {"id": "draft_xyz"}}}})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = await adapter.write_chunk(CHUNK)
    assert json.loads(ref.location)["draft_id"] == "draft_xyz"


@pytest.mark.asyncio
async def test_read_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"data": {"draft": {"content": {"markdown": CHUNK}}}})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = StoredChunkRef(adapter_name="hashnode-post", location=json.dumps({"draft_id": "draft_xyz"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    a = HashnodePostAdapter(access_token=HN_TOKEN, publication_id=HN_PUB)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
