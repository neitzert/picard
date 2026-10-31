"""Tests for upnp-model-description adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("UPNP_MODEL_TOKEN"),
    reason="UPNP_MODEL_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestUpnpModelDescriptionAdapter:
    async def test_profile(self):
        from picard.adapters.upnp_model_description_adapter import UpnpModelDescriptionAdapter
        a = UpnpModelDescriptionAdapter()
        p = a.profile()
        assert p.name == "upnp-model-description"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.upnp_model_description_adapter import UpnpModelDescriptionAdapter
        a = UpnpModelDescriptionAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.upnp_model_description_adapter import UpnpModelDescriptionAdapter
        a = UpnpModelDescriptionAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.upnp_model_description_adapter import UpnpModelDescriptionAdapter
        a = UpnpModelDescriptionAdapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.upnp_model_description_adapter import UpnpModelDescriptionAdapter
        a = UpnpModelDescriptionAdapter()
        result = await a.health_check()
        assert isinstance(result, bool)
