"""Tests for the CoAP resource adapter."""

from __future__ import annotations

import os
import pytest

LIVE = pytest.mark.skipif(not os.getenv("COAP_HOST"), reason="COAP_HOST not set")


def test_import_requires_aiocoap(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "aiocoap", None)
    if "picard.adapters.coap_resource_adapter" in sys.modules:
        del sys.modules["picard.adapters.coap_resource_adapter"]
    with pytest.raises((ImportError, SystemError)):
        import picard.adapters.coap_resource_adapter


def test_import_succeeds():
    pytest.importorskip("aiocoap")
    from picard.adapters.coap_resource_adapter import CoapResourceAdapter
    assert CoapResourceAdapter().profile().name == "coap-resource"


@LIVE
@pytest.mark.asyncio
async def test_live_roundtrip():
    from picard.adapters.coap_resource_adapter import CoapResourceAdapter
    from picard.chunker import Chunk
    a = CoapResourceAdapter(
        host=os.environ["COAP_HOST"],
        port=int(os.environ.get("COAP_PORT", "5683")),
    )
    enc = Chunk(version=1, manifest_id="live", block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()
    ref = await a.write_chunk(enc)
    assert await a.read_chunk(ref) == enc
    await a.close()
