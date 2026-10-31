"""Tests for the Sentry issue note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.sentry_note_adapter import SentryNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("SENTRY_AUTH_TOKEN"), reason="SENTRY_AUTH_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestSentryNoteAdapter:
    async def test_profile(self):
        assert SentryNoteAdapter().profile().name == "sentry-note"

    async def test_write_read(self):
        a = SentryNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await SentryNoteAdapter().read_chunk(StoredChunkRef(adapter_name="sentry-note", location='{"note_id":"x"}'))

    async def test_delete(self):
        a = SentryNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = SentryNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = SentryNoteAdapter(auth_token="t", org_slug="myorg")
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
        a = SentryNoteAdapter(
            auth_token=os.environ["SENTRY_AUTH_TOKEN"],
            org_slug=os.environ.get("SENTRY_ORG_SLUG", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
