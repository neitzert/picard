"""Tests for twitch-channel-desc adapter."""
import json
import os
import pytest
from picard.adapters.twitch_channel_desc_adapter import TwitchChannelDescAdapter
from picard.adapters.base import StoredChunkRef

TWITCH_CLIENT = os.getenv("TWITCH_CLIENT_ID", "")
TWITCH_TOKEN = os.getenv("TWITCH_OAUTH_TOKEN", "")
TWITCH_BROADCASTER = os.getenv("TWITCH_BROADCASTER_ID", "")
LIVE = pytest.mark.skipif(
    not (TWITCH_CLIENT and TWITCH_TOKEN and TWITCH_BROADCASTER),
    reason="TWITCH_CLIENT_ID, TWITCH_OAUTH_TOKEN, or TWITCH_BROADCASTER_ID not set"
)
CHUNK = "PCHK:2:testmanifest:0:0:1:dGVzdA=="


@pytest.fixture
def adapter():
    return TwitchChannelDescAdapter(client_id="fake_cid", oauth_token="fake_tok", broadcaster_id="12345")


def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "twitch-channel-desc"
    assert p.max_chunk_bytes > 0


@pytest.mark.asyncio
async def test_write_read_cache(adapter):
    adapter._cache["tok1"] = CHUNK
    ref = StoredChunkRef(adapter_name="twitch-channel-desc", location=json.dumps({"broadcaster_id": "12345", "token": "tok1"}))
    result = await adapter.read_chunk(ref)
    assert result == CHUNK


@pytest.mark.asyncio
async def test_list_chunks(adapter):
    adapter._cache["tok2"] = CHUNK
    refs = await adapter.list_chunks("testmanifest")
    assert len(refs) >= 1


@pytest.mark.asyncio
async def test_delete(adapter):
    adapter._cache["tok3"] = CHUNK
    ref = StoredChunkRef(adapter_name="twitch-channel-desc", location=json.dumps({"broadcaster_id": "12345", "token": "tok3"}))
    ok = await adapter.delete_chunk(ref)
    assert ok is True


@LIVE
@pytest.mark.asyncio
async def test_live_health():
    a = TwitchChannelDescAdapter(client_id=TWITCH_CLIENT, oauth_token=TWITCH_TOKEN, broadcaster_id=TWITCH_BROADCASTER)
    result = await a.health_check()
    assert isinstance(result, bool)
    await a.close()
