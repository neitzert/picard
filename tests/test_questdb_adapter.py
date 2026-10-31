"""Tests for the QuestDB adapter -- mocked, no QuestDB required."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.questdb_adapter import QuestDBAdapter
from picard.chunker import Chunk


def _encoded(manifest_id: str = "m1", block: int = 0, idx: int = 0) -> str:
    return Chunk(
        version=1,
        manifest_id=manifest_id,
        block_index=block,
        chunk_index=idx,
        total_chunks=1,
        payload=b"questdb-payload",
    ).encode()


def _http_mock(dataset=None):
    session = AsyncMock()
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"dataset": dataset or []}
    resp.status_code = 200
    session.get.return_value = resp
    return session


@pytest.mark.asyncio
class TestQuestDBAdapter:
    def _make(self):
        return QuestDBAdapter(host="localhost")

    async def test_profile(self):
        a = self._make()
        p = a.profile()
        assert p.name == "questdb"
        assert p.persistent is True

    async def test_row_id(self):
        a = self._make()
        assert a._row_id("m1", 0, 2) == "m1:0:2"

    async def test_read_chunk(self):
        a = self._make()
        enc = _encoded("mtest", 0, 0)
        a._http = _http_mock(dataset=[[enc]])

        ref = StoredChunkRef(
            adapter_name="questdb",
            location=json.dumps({"manifest_id": "mtest", "row_id": "mtest:0:0"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_missing(self):
        a = self._make()
        a._http = _http_mock(dataset=[])

        ref = StoredChunkRef(
            adapter_name="questdb",
            location=json.dumps({"manifest_id": "nope", "row_id": "nope:0:0"}),
        )
        with pytest.raises(ValueError):
            await a.read_chunk(ref)

    async def test_list_chunks(self):
        a = self._make()
        row_ids = [["m1:0:0"], ["m1:0:1"], ["m1:0:2"]]
        a._http = _http_mock(dataset=row_ids)
        refs = await a.list_chunks("m1")
        assert len(refs) == 3

    async def test_health_check_ok(self):
        a = self._make()
        a._http = _http_mock()
        assert await a.health_check()

    async def test_health_check_fail(self):
        a = self._make()
        a._http = None
        with patch("httpx.AsyncClient", side_effect=ConnectionError("no server")):
            assert not await a.health_check()
