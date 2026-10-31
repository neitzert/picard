"""Tests for the ESPHome key-value adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.esphome_key_adapter import ESPHomeKeyAdapter

LIVE = pytest.mark.skipif(not os.getenv("ESPHOME_HOST"), reason="ESPHOME_HOST not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestESPHomeKeyAdapter:
    async def test_profile(self):
        assert ESPHomeKeyAdapter().profile().name == "esphome-key"

    async def test_write_read(self):
        a = ESPHomeKeyAdapter(host="esp.local")
        enc = _enc()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = ESPHomeKeyAdapter(host="esp.local")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(Exception):
            await a.read_chunk(StoredChunkRef(adapter_name="esphome-key", location='{"key":"x"}'))

    async def test_delete(self):
        a = ESPHomeKeyAdapter(host="esp.local")
        write_resp = AsyncMock()
        write_resp.__aenter__ = AsyncMock(return_value=write_resp)
        write_resp.__aexit__ = AsyncMock(return_value=False)
        write_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=write_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = ESPHomeKeyAdapter(host="esp.local")
        write_resp = AsyncMock()
        write_resp.__aenter__ = AsyncMock(return_value=write_resp)
        write_resp.__aexit__ = AsyncMock(return_value=False)
        write_resp.status = 200
        session = AsyncMock()
        session.post = MagicMock(return_value=write_resp)
        a._get_session = AsyncMock(return_value=session)
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = ESPHomeKeyAdapter(host="esp.local")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = ESPHomeKeyAdapter(host=os.environ["ESPHOME_HOST"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
