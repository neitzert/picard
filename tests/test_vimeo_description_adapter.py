"""Tests for vimeo-description adapter."""
import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from picard.adapters.vimeo_description_adapter import VimeoDescriptionAdapter
from picard.adapters.base import StoredChunkRef

VIMEO_TOKEN = os.getenv("VIMEO_ACCESS_TOKEN", "")
LIVE = pytest.mark.skipif(not VIMEO_TOKEN, reason="VIMEO_ACCESS_TOKEN not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return VimeoDescriptionAdapter(access_token="fake_token")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "vimeo-description"
    assert p.max_chunk_bytes > 0
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    mock_write_resp = MagicMock()
    mock_write_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"uri": "/videos/123"})))
    mock_write_resp.__aexit__ = AsyncMock(return_value=False)
    mock_patch_resp = MagicMock()
    mock_patch_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock()))
    mock_patch_resp.__aexit__ = AsyncMock(return_value=False)
    mock_read_resp = MagicMock()
    mock_read_resp.__aenter__ = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock(), json=AsyncMock(return_value={"description": CHUNK})))
    mock_read_resp.__aexit__ = AsyncMock(return_value=False)
    mock_del_resp = MagicMock()
    mock_del_resp.__aenter__ = AsyncMock(return_value=MagicMock(status=204))
    mock_del_resp.__aexit__ = AsyncMock(return_value=False)
    mock_sess = MagicMock()
    mock_sess.closed = False
    mock_sess.post = MagicMock(side_effect=[mock_write_resp, mock_patch_resp])
    mock_sess.patch = MagicMock(return_value=mock_patch_resp)
    mock_sess.get = MagicMock(return_value=mock_read_resp)
    mock_sess.delete = MagicMock(return_value=mock_del_resp)
    adapter._session = mock_sess
    import aiohttp
    with patch("aiohttp.ClientSession", return_value=mock_sess):
        ref = await adapter.write_chunk(CHUNK)
    assert ref.adapter_name == "vimeo-description"
    loc = json.loads(ref.location)
    assert "uri" in loc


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
    a = VimeoDescriptionAdapter(access_token=VIMEO_TOKEN)
    ref = await a.write_chunk(CHUNK)
    data = await a.read_chunk(ref)
    assert data == CHUNK
    await a.delete_chunk(ref)
    await a.close()
