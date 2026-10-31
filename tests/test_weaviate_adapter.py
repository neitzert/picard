"""Tests for the Weaviate adapter -- mocked, no Weaviate instance required."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.weaviate_adapter import WeaviateAdapter, _chunk_uuid
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"weaviate-payload",
    ).encode()


class TestChunkUUID:
    def test_deterministic(self):
        u1 = _chunk_uuid("m1", 0, 0)
        u2 = _chunk_uuid("m1", 0, 0)
        assert u1 == u2

    def test_different_coords(self):
        assert _chunk_uuid("m1", 0, 0) != _chunk_uuid("m1", 0, 1)


@pytest.mark.asyncio
class TestWeaviateAdapter:
    def _make_adapter(self):
        a = WeaviateAdapter(url="http://localhost:8080")
        return a

    async def test_profile(self):
        a = self._make_adapter()
        p = a.profile()
        assert p.name == "weaviate"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._make_adapter()
        enc = _encoded("mtest", 0, 0)

        mock_client = MagicMock()
        mock_col = MagicMock()
        mock_client.collections.get.return_value = mock_col
        mock_client.collections.exists.return_value = True

        obj_uuid = _chunk_uuid("mtest", 0, 0)
        mock_obj = MagicMock()
        mock_obj.properties = {"data": enc}
        mock_col.query.fetch_object_by_id.return_value = mock_obj

        a._client = mock_client

        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "weaviate"
        loc = json.loads(ref.location)
        assert loc["uuid"] == obj_uuid

        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make_adapter()
        mock_client = MagicMock()
        mock_col = MagicMock()
        mock_client.collections.get.return_value = mock_col
        mock_col.query.fetch_object_by_id.return_value = None
        a._client = mock_client

        ref = StoredChunkRef(
            adapter_name="weaviate",
            location=json.dumps({"manifest_id": "m1", "uuid": "fake-uuid"}),
        )
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_delete(self):
        a = self._make_adapter()
        mock_client = MagicMock()
        mock_col = MagicMock()
        mock_client.collections.get.return_value = mock_col
        a._client = mock_client

        ref = StoredChunkRef(
            adapter_name="weaviate",
            location=json.dumps({"manifest_id": "m1", "uuid": "some-uuid"}),
        )
        assert await a.delete_chunk(ref)
        mock_col.data.delete_by_id.assert_called_once_with("some-uuid")

    async def test_health_check_ok(self):
        a = self._make_adapter()
        mock_client = MagicMock()
        mock_client.is_ready.return_value = True
        a._client = mock_client
        assert await a.health_check()

    async def test_health_check_fail(self):
        a = self._make_adapter()
        mock_client = MagicMock()
        mock_client.is_ready.side_effect = ConnectionError("no server")
        a._client = mock_client
        assert not await a.health_check()
