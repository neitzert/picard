"""Tests for the Turso adapter -- mocked HTTP, no Turso account required."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.turso_adapter import TursoAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"turso-payload",
    ).encode()


def _mock_exec_result(rows=None):
    return [
        {
            "response": {
                "result": {
                    "rows": rows or []
                }
            }
        }
    ]


@pytest.mark.asyncio
class TestTursoAdapter:
    def _make(self):
        return TursoAdapter(
            db_url="https://mydb-org.turso.io",
            auth_token="tk_test",
        )

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "turso"
        assert p.persistent is True

    async def test_write_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._initialized = True

        session = AsyncMock()
        resp = MagicMock()
        resp.status_code = 200
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {"results": _mock_exec_result()}
        session.post.return_value = resp
        a._session = session

        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "turso"
        loc = json.loads(ref.location)
        assert loc["manifest_id"] == "mtest"

    async def test_read_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._initialized = True

        session = AsyncMock()
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {
            "results": _mock_exec_result(
                rows=[[{"type": "text", "value": enc}]]
            )
        }
        session.post.return_value = resp
        a._session = session

        ref = StoredChunkRef(
            adapter_name="turso",
            location=json.dumps({"manifest_id": "mtest", "block_index": 0, "chunk_index": 0}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make()
        a._initialized = True

        session = AsyncMock()
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {"results": _mock_exec_result(rows=[])}
        session.post.return_value = resp
        a._session = session

        ref = StoredChunkRef(
            adapter_name="turso",
            location=json.dumps({"manifest_id": "nope", "block_index": 0, "chunk_index": 0}),
        )
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_health_check_ok(self):
        a = self._make()
        a._initialized = True
        session = AsyncMock()
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {"results": _mock_exec_result()}
        session.post.return_value = resp
        a._session = session
        assert await a.health_check()
