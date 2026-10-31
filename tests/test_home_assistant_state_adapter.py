"""Tests for the Home Assistant state adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.home_assistant_state_adapter import HomeAssistantStateAdapter

LIVE = pytest.mark.skipif(not os.getenv("HA_TOKEN"), reason="HA_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestHomeAssistantStateAdapter:
    async def test_profile(self):
        assert HomeAssistantStateAdapter().profile().name == "home-assistant-state"

    async def test_write_read(self):
        a = HomeAssistantStateAdapter(base_url="http://ha.local:8123", token="t")
        enc = _enc()
        write_resp = AsyncMock()
        write_resp.__aenter__ = AsyncMock(return_value=write_resp)
        write_resp.__aexit__ = AsyncMock(return_value=False)
        write_resp.status = 200
        write_resp.json = AsyncMock(return_value={"state": "stored", "entity_id": "sensor.picard_1"})
        read_resp = AsyncMock()
        read_resp.__aenter__ = AsyncMock(return_value=read_resp)
        read_resp.__aexit__ = AsyncMock(return_value=False)
        read_resp.status = 200
        read_resp.json = AsyncMock(return_value={"state": "stored", "attributes": {"picard_chunk": enc.decode() if isinstance(enc, bytes) else enc}})
        session = AsyncMock()
        session.post = MagicMock(return_value=write_resp)
        session.get = MagicMock(return_value=read_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "home-assistant-state"

    async def test_read_miss(self):
        a = HomeAssistantStateAdapter(base_url="http://ha.local:8123", token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(Exception):
            await a.read_chunk(StoredChunkRef(adapter_name="home-assistant-state", location='{"entity_id":"sensor.x"}'))

    async def test_health(self):
        a = HomeAssistantStateAdapter(base_url="http://ha.local:8123", token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"message": "API running."})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = HomeAssistantStateAdapter(
            base_url=os.environ.get("HA_BASE_URL", "http://homeassistant.local:8123"),
            token=os.environ["HA_TOKEN"],
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
