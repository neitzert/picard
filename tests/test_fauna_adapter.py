"""Tests for the Fauna adapter -- mocked HTTP, no Fauna account required."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.fauna_adapter import FaunaAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"fauna-payload",
    ).encode()


def _mock_session(result=None):
    session = AsyncMock()
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"data": result}
    session.post.return_value = resp
    return session


@pytest.mark.asyncio
class TestFaunaAdapter:
    def _make(self):
        return FaunaAdapter(secret="secret_test")

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "fauna"
        assert p.persistent is True

    async def test_write_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._initialized = True
        a._session = _mock_session(result={"id": "123", "chunk_id": "mtest:0:0"})

        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "fauna"
        loc = json.loads(ref.location)
        assert loc["manifest_id"] == "mtest"

    async def test_read_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._initialized = True
        a._session = _mock_session(result={"id": "123", "data": enc})

        ref = StoredChunkRef(
            adapter_name="fauna",
            location=json.dumps(
                {"manifest_id": "mtest", "doc_id": "123", "chunk_id": "mtest:0:0"}
            ),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make()
        a._initialized = True
        a._session = _mock_session(result=None)

        ref = StoredChunkRef(
            adapter_name="fauna",
            location=json.dumps(
                {"manifest_id": "nope", "doc_id": "0", "chunk_id": "nope:0:0"}
            ),
        )
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_health_check_ok(self):
        a = self._make()
        a._session = _mock_session(result=2)
        assert await a.health_check()

    async def test_health_check_fail(self):
        a = self._make()
        a._session = _mock_session(result=None)
        assert not await a.health_check()
