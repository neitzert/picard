"""Tests for the PagerDuty incident note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.pagerduty_note_adapter import PagerDutyNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("PAGERDUTY_API_TOKEN"), reason="PAGERDUTY_API_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestPagerDutyNoteAdapter:
    async def test_profile(self):
        assert PagerDutyNoteAdapter().profile().name == "pagerduty-note"

    async def test_write_read(self):
        a = PagerDutyNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await PagerDutyNoteAdapter().read_chunk(StoredChunkRef(adapter_name="pagerduty-note", location='{"note_id":"x"}'))

    async def test_delete(self):
        a = PagerDutyNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = PagerDutyNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_from_email_in_headers(self):
        a = PagerDutyNoteAdapter(api_token="t", from_email="me@example.com")
        h = a._headers()
        assert h["From"] == "me@example.com"

    async def test_health(self):
        a = PagerDutyNoteAdapter(api_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 401
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = PagerDutyNoteAdapter(api_token=os.environ["PAGERDUTY_API_TOKEN"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
