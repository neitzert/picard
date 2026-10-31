"""Tests for artstation-submission adapter."""
import json
import os
import pytest
from picard.adapters.artstation_submission_adapter import ArtstationSubmissionAdapter
from picard.adapters.base import StoredChunkRef

AS_KEY = os.getenv("ARTSTATION_API_KEY", "")
AS_COOKIE = os.getenv("ARTSTATION_SESSION_COOKIE", "")
LIVE = pytest.mark.skipif(not (AS_KEY or AS_COOKIE), reason="ARTSTATION_API_KEY or ARTSTATION_SESSION_COOKIE not set")
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return ArtstationSubmissionAdapter(api_key="fake_key")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "artstation-submission"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_cache_roundtrip(adapter):
    adapter._cache["pid1"] = CHUNK
    ref = StoredChunkRef(adapter_name="artstation-submission", location=json.dumps({"project_id": "pid1"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    adapter._cache["pid2"] = CHUNK
    refs = await adapter.list_chunks("testmanifest")
    locs = [json.loads(r.location)["project_id"] for r in refs]
    assert "pid2" in locs


@pytest.mark.asyncio
async def test_delete_not_in_cache(adapter):
    ref = StoredChunkRef(adapter_name="artstation-submission", location=json.dumps({"project_id": "nonexistent"}))
    ok = await adapter.delete_chunk(ref)
    assert ok is False


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = ArtstationSubmissionAdapter(api_key=AS_KEY, session_cookie=AS_COOKIE)
    result = await a.health_check()
    assert isinstance(result, bool)
    await a.close()
