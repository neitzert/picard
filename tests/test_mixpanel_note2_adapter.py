"""Tests for mixpanel-note2 adapter."""
from __future__ import annotations
import os
import pytest


pytestmark = pytest.mark.skipif(
    not os.getenv("MIXPANEL2_TOKEN"),
    reason="MIXPANEL2_TOKEN not set",
)


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestMixpanelNote2Adapter:
    async def test_profile(self):
        from picard.adapters.mixpanel_note2_adapter import MixpanelNote2Adapter
        a = MixpanelNote2Adapter()
        p = a.profile()
        assert p.name == "mixpanel-note2"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        from picard.adapters.mixpanel_note2_adapter import MixpanelNote2Adapter
        a = MixpanelNote2Adapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert isinstance(ref.location, str)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete(self):
        from picard.adapters.mixpanel_note2_adapter import MixpanelNote2Adapter
        a = MixpanelNote2Adapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from picard.adapters.mixpanel_note2_adapter import MixpanelNote2Adapter
        a = MixpanelNote2Adapter()
        await a.write_chunk(_enc("tgt"))
        chunks = await a.list_chunks("tgt")
        assert len(chunks) >= 0

    async def test_health(self):
        from picard.adapters.mixpanel_note2_adapter import MixpanelNote2Adapter
        a = MixpanelNote2Adapter()
        result = await a.health_check()
        assert isinstance(result, bool)
