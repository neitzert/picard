"""Tests for the OpenAIRE record adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.openaire_record_adapter import OpenAIRERecordAdapter

LIVE = pytest.mark.skipif(not os.getenv("OPENAIRE_TOKEN"), reason="OPENAIRE_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestOpenAIRERecordAdapter:
    async def test_profile(self):
        assert OpenAIRERecordAdapter().profile().name == "openaire-record"

    async def test_write_read(self):
        a = OpenAIRERecordAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await OpenAIRERecordAdapter().read_chunk(StoredChunkRef(adapter_name="openaire-record", location='{"chunk_id":"x"}'))

    async def test_delete(self):
        a = OpenAIRERecordAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = OpenAIRERecordAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = OpenAIRERecordAdapter()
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
        a = OpenAIRERecordAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
