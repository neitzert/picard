"""Tests for dribbble-shot adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from picard.adapters.dribbble_shot_adapter import DribbbleShotAdapter
from picard.adapters.base import StoredChunkRef

DB_TOKEN = os.getenv("DRIBBBLE_ACCESS_TOKEN", "")
LIVE = pytest.mark.skipif(not DB_TOKEN, reason="DRIBBBLE_ACCESS_TOKEN not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return DribbbleShotAdapter(access_token="fake_tok")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "dribbble-shot"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"id": 9001})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "dribbble-shot"
    assert json.loads(ref.location)["shot_id"] == 9001


@pytest.mark.asyncio
async def test_read_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"description": CHUNK})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.get = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = StoredChunkRef(adapter_name="dribbble-shot", location=json.dumps({"shot_id": 9001}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    a = DribbbleShotAdapter(access_token=DB_TOKEN)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
