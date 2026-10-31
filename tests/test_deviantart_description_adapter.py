"""Tests for deviantart-description adapter."""
import json
import os
import pytest
from picard.adapters.deviantart_description_adapter import DeviantArtDescriptionAdapter
from picard.adapters.base import StoredChunkRef

DA_CLIENT = os.getenv("DEVIANTART_CLIENT_ID", "")
DA_SECRET = os.getenv("DEVIANTART_CLIENT_SECRET", "")
DA_REFRESH = os.getenv("DEVIANTART_REFRESH_TOKEN", "")
LIVE = pytest.mark.skipif(
    not (DA_CLIENT and DA_SECRET and DA_REFRESH),
    reason="DEVIANTART_CLIENT_ID/SECRET/REFRESH_TOKEN not set"
)
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    a = DeviantArtDescriptionAdapter(client_id="fake", client_secret="fake", refresh_token="fake")
    a._access_token = "fake_access"
    return a


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "deviantart-description"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_cache_read(adapter):
    adapter._cache["did1"] = CHUNK
    ref = StoredChunkRef(adapter_name="deviantart-description", location=json.dumps({"deviationid": "did1"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_cache_miss_raises(adapter):
    ref = StoredChunkRef(adapter_name="deviantart-description", location=json.dumps({"deviationid": "nonexistent"}))
    with pytest.raises(KeyError):
        await adapter.read_chunk(ref)


@pytest.mark.asyncio
async def test_list_and_delete(adapter):
    adapter._cache["did2"] = CHUNK
    refs = await adapter.list_chunks("testmanifest")
    assert any("did2" in json.loads(r.location).get("deviationid", "") for r in refs)
    ref = StoredChunkRef(adapter_name="deviantart-description", location=json.dumps({"deviationid": "did2"}))
    ok = await adapter.delete_chunk(ref)
    assert ok is True


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = DeviantArtDescriptionAdapter(client_id=DA_CLIENT, client_secret=DA_SECRET, refresh_token=DA_REFRESH)
    result = await a.health_check()
    assert isinstance(result, bool)
    await a.close()
