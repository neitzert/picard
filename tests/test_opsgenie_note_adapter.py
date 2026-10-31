"""Tests for the OpsGenie alert note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.opsgenie_note_adapter import OpsGenieNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("OPSGENIE_API_KEY"), reason="OPSGENIE_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestOpsGenieNoteAdapter:
    async def test_profile(self):
        assert OpsGenieNoteAdapter().profile().name == "opsgenie-note"

    async def test_write_caches(self):
        a = OpsGenieNoteAdapter(api_key="k")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 202
        resp.json = AsyncMock(return_value={"requestId": "req123"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await OpsGenieNoteAdapter().read_chunk(StoredChunkRef(adapter_name="opsgenie-note", location='{"alert_id":"x"}'))

    async def test_delete_miss(self):
        a = OpsGenieNoteAdapter()
        assert await a.delete_chunk(StoredChunkRef(adapter_name="opsgenie-note", location='{"alert_id":"x"}')) is False

    async def test_list(self):
        a = OpsGenieNoteAdapter()
        a._cache['{"alert_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = OpsGenieNoteAdapter(api_key="k")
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
        a = OpsGenieNoteAdapter(api_key=os.environ["OPSGENIE_API_KEY"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
