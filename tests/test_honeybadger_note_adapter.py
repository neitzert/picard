"""Tests for the Honeybadger fault note adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.honeybadger_note_adapter import HoneybadgerNoteAdapter

LIVE = pytest.mark.skipif(not os.getenv("HONEYBADGER_API_KEY"), reason="HONEYBADGER_API_KEY not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestHoneybadgerNoteAdapter:
    async def test_profile(self):
        assert HoneybadgerNoteAdapter().profile().name == "honeybadger-note"

    async def test_write_read(self):
        a = HoneybadgerNoteAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await HoneybadgerNoteAdapter().read_chunk(StoredChunkRef(adapter_name="honeybadger-note", location='{"note_id":"x"}'))

    async def test_delete(self):
        a = HoneybadgerNoteAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        a = HoneybadgerNoteAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await HoneybadgerNoteAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = HoneybadgerNoteAdapter(api_key=os.environ["HONEYBADGER_API_KEY"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
