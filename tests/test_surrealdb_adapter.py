"""Tests for the SurrealDB adapter -- mocked HTTP, no SurrealDB required."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.surrealdb_adapter import SurrealDBAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"surreal-payload",
    ).encode()


def _make_mock_session():
    session = AsyncMock()
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = [{"result": []}]
    resp.raise_for_status = MagicMock()
    session.put.return_value = resp
    session.get.return_value = resp
    session.delete.return_value = resp
    session.post.return_value = resp
    return session


@pytest.mark.asyncio
class TestSurrealDBAdapter:
    def _make(self):
        return SurrealDBAdapter(
            url="http://localhost:8000",
            user="root",
            password="root",
            namespace="test",
            database="test",
        )

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "surrealdb"
        assert p.persistent is True

    async def test_write_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        session = _make_mock_session()
        put_resp = MagicMock()
        put_resp.status_code = 200
        put_resp.raise_for_status = MagicMock()
        put_resp.json.return_value = {}
        session.put.return_value = put_resp
        a._session = session

        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "surrealdb"
        session.put.assert_called_once()

    async def test_read_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        session = _make_mock_session()
        read_resp = MagicMock()
        read_resp.status_code = 200
        read_resp.raise_for_status = MagicMock()
        read_resp.json.return_value = [{"result": [{"data": enc}]}]
        session.get.return_value = read_resp
        a._session = session

        ref = StoredChunkRef(
            adapter_name="surrealdb",
            location=json.dumps({"manifest_id": "mtest", "record_id": "picard_chunks:mtest_0_0"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make()
        session = _make_mock_session()
        read_resp = MagicMock()
        read_resp.status_code = 200
        read_resp.raise_for_status = MagicMock()
        read_resp.json.return_value = [{"result": []}]
        session.get.return_value = read_resp
        a._session = session

        ref = StoredChunkRef(
            adapter_name="surrealdb",
            location=json.dumps({"manifest_id": "nope", "record_id": "picard_chunks:nope_0_0"}),
        )
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_health_check_ok(self):
        a = self._make()
        session = _make_mock_session()
        health_resp = MagicMock()
        health_resp.status_code = 200
        health_resp.raise_for_status = MagicMock()
        session.get.return_value = health_resp
        a._session = session
        assert await a.health_check()

    async def test_health_check_fail(self):
        a = self._make()
        a._session = None
        with patch("httpx.AsyncClient", side_effect=Exception("no server")):
            assert not await a.health_check()
