"""Tests for the AMQP message adapter (aio_pika-based)."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("AMQP_URL"), reason="AMQP_URL not set")


def test_import_requires_aio_pika(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "aio_pika", None)
    if "picard.adapters.amqp_message_adapter" in sys.modules:
        del sys.modules["picard.adapters.amqp_message_adapter"]
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.amqp_message_adapter


def test_import_succeeds():
    pytest.importorskip("aio_pika")
    from picard.adapters.amqp_message_adapter import AmqpMessageAdapter
    assert AmqpMessageAdapter().profile().name == "amqp-message"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.amqp_message_adapter import AmqpMessageAdapter
    from picard.chunker import Chunk
    a = AmqpMessageAdapter(url=os.environ["AMQP_URL"])
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
