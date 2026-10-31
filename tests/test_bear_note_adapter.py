"""Tests for the Bear note adapter (macOS only)."""

from __future__ import annotations

import os
import sys
import pytest

LIVE = pytest.mark.skipif(not os.getenv("BEAR_TOKEN"), reason="BEAR_TOKEN not set")


def test_import_requires_darwin():
    if sys.platform != "darwin":
        if "picard.adapters.bear_note_adapter" in sys.modules:
            del sys.modules["picard.adapters.bear_note_adapter"]
        with pytest.raises(ImportError):
            import picard.adapters.bear_note_adapter


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_import_succeeds_on_darwin():
    from picard.adapters.bear_note_adapter import BearNoteAdapter
    assert BearNoteAdapter().profile().name == "bear-note"


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
@pytest.mark.asyncio
async def test_write_read():
    from picard.adapters.bear_note_adapter import BearNoteAdapter
    from picard.chunker import Chunk
    a = BearNoteAdapter()
    enc = Chunk(version=1, manifest_id="m1", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc


@LIVE
@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.bear_note_adapter import BearNoteAdapter
    from picard.chunker import Chunk
    a = BearNoteAdapter(token=os.environ["BEAR_TOKEN"])
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
