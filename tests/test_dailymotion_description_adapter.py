"""Tests for dailymotion-description adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from picard.adapters.dailymotion_description_adapter import DailymotionDescriptionAdapter
from picard.adapters.base import StoredChunkRef

DM_KEY = os.getenv("DAILYMOTION_API_KEY", "")
DM_SECRET = os.getenv("DAILYMOTION_API_SECRET", "")
DM_USER = os.getenv("DAILYMOTION_USERNAME", "")
DM_PASS = os.getenv("DAILYMOTION_PASSWORD", "")
LIVE = pytest.mark.skipif(
    not (DM_KEY and DM_SECRET and DM_USER and DM_PASS),
    reason="DAILYMOTION_API_KEY/SECRET/USERNAME/PASSWORD not set"
)
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    a = DailymotionDescriptionAdapter(api_key="fake", api_secret="fake", username="user", password="pass")
    a._access_token = "fake_access"
    return a


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "dailymotion-description"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_chunk(adapter):
    mock_resp = MagicMock()
    mock_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"id": "x123"})))
    mock_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(return_value=mock_resp)
    adapter._session = mock_sess
    ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "dailymotion-description"
    assert json.loads(ref.location)["video_id"] == "x123"


@pytest.mark.asyncio
async def test_health_no_token():
    a = DailymotionDescriptionAdapter()
    result = await a.health_check()
    assert result is False


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    a = DailymotionDescriptionAdapter(api_key=DM_KEY, api_secret=DM_SECRET, username=DM_USER, password=DM_PASS)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
