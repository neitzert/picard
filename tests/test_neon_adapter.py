"""Tests for the Neon adapter -- requires NEON_DATABASE_URL env var."""

from __future__ import annotations

import json
import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("NEON_DATABASE_URL"),
    reason="NEON_DATABASE_URL not set",
)

from picard.adapters.base import StoredChunkRef
from picard.adapters.neon_adapter import NeonAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"neon-payload",
    ).encode()


@pytest.fixture
async def adapter():
    a = NeonAdapter()
    yield a
    await a.close()


@pytest.mark.asyncio
class TestNeonAdapter:
    async def test_profile(self, adapter):
        p = adapter.profile()
        assert p.name == "neon"
        assert p.persistent is True

    async def test_round_trip(self, adapter):
        enc = _encoded("mneon", 0, 0)
        ref = await adapter.write_chunk(enc)
        result = await adapter.read_chunk(ref)
        assert result == enc
        await adapter.delete_chunk(ref)

    async def test_list_chunks(self, adapter):
        for i in range(3):
            await adapter.write_chunk(_encoded("mneonlist", 0, i))
        refs = await adapter.list_chunks("mneonlist")
        assert len(refs) >= 3
        for ref in refs:
            await adapter.delete_chunk(ref)

    async def test_health_check(self, adapter):
        assert await adapter.health_check()
