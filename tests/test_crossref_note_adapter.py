"""Tests for the CrossRef metadata note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.crossref_note_adapter import CrossrefNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("CROSSREF_MAILTO"), reason="CROSSREF_MAILTO not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestCrossrefNoteAdapter:
    async def test_profile(self):
        assert CrossrefNoteAdapter().profile().name == "crossref-note"

    async def test_write_read(self):
        a = CrossrefNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await CrossrefNoteAdapter().read_chunk(StoredChunkRef(adapter_name="crossref-note", location='{"chunk_id":"x"}'))

    async def test_delete(self):
        a = CrossrefNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = CrossrefNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = CrossrefNoteAdapter(mailto="test@example.com")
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
        a = CrossrefNoteAdapter(mailto=os.environ["CROSSREF_MAILTO"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
