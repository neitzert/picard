"""Tests for the Milvus adapter -- mocked pymilvus, no Milvus required."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.milvus_adapter import MilvusAdapter, _chunk_pk
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"milvus-payload",
    ).encode()


class TestChunkPK:
    def test_deterministic(self):
        pk1 = _chunk_pk("m1", 0, 0)
        pk2 = _chunk_pk("m1", 0, 0)
        assert pk1 == pk2

    def test_positive(self):
        assert _chunk_pk("m1", 0, 0) > 0

    def test_different(self):
        assert _chunk_pk("m1", 0, 0) != _chunk_pk("m1", 0, 1)


@pytest.mark.asyncio
class TestMilvusAdapter:
    def _make(self):
        return MilvusAdapter(host="localhost", port=19530)

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "milvus"
        assert p.persistent is True

    async def test_write_and_read(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)

        mock_col = MagicMock()
        mock_col.query.return_value = [{"data": enc}]

        pymilvus_mock = MagicMock()
        pymilvus_mock.connections = MagicMock()
        pymilvus_mock.utility.has_collection.return_value = True
        pymilvus_mock.Collection.return_value = mock_col
        pymilvus_mock.CollectionSchema = MagicMock()
        pymilvus_mock.FieldSchema = MagicMock()
        pymilvus_mock.DataType = MagicMock()

        import sys
        sys.modules.setdefault("pymilvus", pymilvus_mock)

        a._connected = True
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "milvus"
        loc = json.loads(ref.location)
        assert loc["manifest_id"] == "mtest"

    async def test_health_check_fail(self):
        a = self._make()

        pymilvus_mock = MagicMock()
        pymilvus_mock.connections.connect.side_effect = Exception("no server")

        import sys
        orig = sys.modules.get("pymilvus")
        sys.modules["pymilvus"] = pymilvus_mock
        try:
            assert not await a.health_check()
        finally:
            if orig is None:
                del sys.modules["pymilvus"]
            else:
                sys.modules["pymilvus"] = orig
