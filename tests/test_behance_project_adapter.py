"""Tests for behance-project adapter."""
import json
import os
import pytest
from picard.adapters.behance_project_adapter import BehanceProjectAdapter
from picard.adapters.base import StoredChunkRef

BH_KEY = os.getenv("BEHANCE_API_KEY", "")
BH_TOKEN = os.getenv("BEHANCE_ACCESS_TOKEN", "")
LIVE = pytest.mark.skipif(not (BH_KEY or BH_TOKEN), reason="BEHANCE_API_KEY or BEHANCE_ACCESS_TOKEN not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return BehanceProjectAdapter(api_key="fake_key", access_token="fake_tok")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "behance-project"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_cache_read(adapter):
    adapter._cache["tok1"] = CHUNK
    ref = StoredChunkRef(adapter_name="behance-project", location=json.dumps({"token": "tok1"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    adapter._cache["tok2"] = CHUNK
    refs = await adapter.list_chunks("testmanifest")
    assert len(refs) >= 1


@pytest.mark.asyncio
async def test_delete_chunk(adapter):
    adapter._cache["tok3"] = CHUNK
    ref = StoredChunkRef(adapter_name="behance-project", location=json.dumps({"token": "tok3"}))
    ok = await adapter.delete_chunk(ref)
    assert ok is True
    assert "tok3" not in adapter._cache


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = BehanceProjectAdapter(api_key=BH_KEY, access_token=BH_TOKEN)
    result = await a.health_check()
    assert isinstance(result, bool)
    await a.close()
