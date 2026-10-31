"""Tests for the IGDB game adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.igdb_game_adapter import IgdbGameAdapter

LIVE = pytest.mark.skipif(not os.getenv("IGDB_CLIENT_ID"), reason="IGDB_CLIENT_ID not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestIgdbGameAdapter:
    async def test_profile(self):
        p = IgdbGameAdapter(client_id="c", access_token="t").profile()
        assert p.name == "igdb-game"

    async def test_write_read(self):
        a = IgdbGameAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = IgdbGameAdapter()
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="igdb-game", location='{"chunk_id":"x"}'))

    async def test_delete(self):
        a = IgdbGameAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = IgdbGameAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = IgdbGameAdapter(client_id="c", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 401
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = IgdbGameAdapter(
            client_id=os.environ["IGDB_CLIENT_ID"],
            access_token=os.environ.get("IGDB_ACCESS_TOKEN", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
