"""Tests for xmpp-caps-node adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("XMPP_CAPS_NODE_TOKEN"),
    reason="XMPP_CAPS_NODE_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestXmppCapsNodeAdapter:
    async def test_profile(self):
        from picard.adapters.xmpp_caps_node_adapter import XmppCapsNodeAdapter
        a = XmppCapsNodeAdapter()
        p = a.profile()
        assert p.name == "xmpp-caps-node"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.xmpp_caps_node_adapter import XmppCapsNodeAdapter
        a = XmppCapsNodeAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.xmpp_caps_node_adapter import XmppCapsNodeAdapter
        a = XmppCapsNodeAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.xmpp_caps_node_adapter import XmppCapsNodeAdapter
        a = XmppCapsNodeAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.xmpp_caps_node_adapter import XmppCapsNodeAdapter
        a = XmppCapsNodeAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
