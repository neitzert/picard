"""Tests for the ESPHome key-value adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.esphome_key_adapter import EspHomeKeyAdapter

LIVE = pytest.mark.skipif(not os.getenv("ESPHOME_HOST"), reason="ESPHOME_HOST not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestEspHomeKeyAdapter:
    async def test_profile(self):
        assert EspHomeKeyAdapter().profile().name == "esphome-key"

    async def test_write_read(self):
        a = EspHomeKeyAdapter(host="esp.local")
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
        with pytest.raises(KeyError):
            await EspHomeKeyAdapter().read_chunk(StoredChunkRef(adapter_name="esphome-key", location='{"key":"x"}'))

    async def test_delete(self):
        a = EspHomeKeyAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = EspHomeKeyAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = EspHomeKeyAdapter(host="esp.local")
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
        a = EspHomeKeyAdapter(host=os.environ["ESPHOME_HOST"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
