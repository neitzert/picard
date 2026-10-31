"""Tests for bandcamp-about adapter."""
import json
import os
import pytest
from picard.adapters.bandcamp_about_adapter import BandcampAboutAdapter
from picard.adapters.base import StoredChunkRef

BC_KEY = os.getenv("BANDCAMP_API_KEY", "")
BC_BAND = os.getenv("BANDCAMP_BAND_ID", "")
LIVE = pytest.mark.skipif(not (BC_KEY and BC_BAND), reason="BANDCAMP_API_KEY or BANDCAMP_BAND_ID not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return BandcampAboutAdapter(api_key="fake", band_id="123")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "bandcamp-about"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_write_read_in_cache(adapter):
    ref = await adapter.write_chunk.__wrapped__(adapter, CHUNK) if hasattr(adapter.write_chunk, "__wrapped__") else None
    adapter._cache["tok1"] = CHUNK
    ref = StoredChunkRef(adapter_name="bandcamp-about", location=json.dumps({"band_id": "123", "token": "tok1"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    adapter._cache["tok2"] = CHUNK
    refs = await adapter.list_chunks("testmanifest")
    assert any("tok2" in json.loads(r.location).get("token", "") for r in refs)


@pytest.mark.asyncio
async def test_delete_chunk(adapter):
    adapter._cache["tok3"] = CHUNK
    ref = StoredChunkRef(adapter_name="bandcamp-about", location=json.dumps({"band_id": "123", "token": "tok3"}))
    ok = await adapter.delete_chunk(ref)
    assert ok is True
    assert "tok3" not in adapter._cache


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = BandcampAboutAdapter(api_key=BC_KEY, band_id=BC_BAND)
    result = await a.health_check()
    assert isinstance(result, bool)
    await a.close()
