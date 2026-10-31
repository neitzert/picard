"""Tests for pixabay-upload adapter."""
import json
import os
import pytest
from picard.adapters.pixabay_upload_adapter import PixabayUploadAdapter
from picard.adapters.base import StoredChunkRef

PB_KEY = os.getenv("PIXABAY_API_KEY", "")
LIVE = pytest.mark.skipif(not PB_KEY, reason="PIXABAY_API_KEY not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return PixabayUploadAdapter(api_key="fake_key")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "pixabay-upload"
    assert p.persistent is False


@pytest.mark.asyncio
async def test_write_read_roundtrip(adapter):
    ref = await adapter.write_chunk(CHUNK)
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    await adapter.write_chunk(CHUNK)
    refs = await adapter.list_chunks("testmanifest")
    assert len(refs) >= 1


@pytest.mark.asyncio
async def test_delete_chunk(adapter):
    ref = await adapter.write_chunk(CHUNK)
    loc = json.loads(ref.location)
    ok = await adapter.delete_chunk(ref)
    assert ok is True
    assert loc["token"] not in adapter._cache


@pytest.mark.asyncio
async def test_health_no_key():
    a = PixabayUploadAdapter(api_key="")
    result = await a.health_check()
    assert result is False


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = PixabayUploadAdapter(api_key=PB_KEY)
    result = await a.health_check()
    assert result is True
    await a.close()
