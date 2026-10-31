"""Tests for the Hygraph content adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.hygraph_content_adapter import HygraphContentAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"hg").encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make(**kw) -> HygraphContentAdapter:
    defaults = dict(endpoint="https://api.hygraph.com/v2/proj/master", auth_token="tok")
    defaults.update(kw)
    return HygraphContentAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "hygraph-content"


@pytest.mark.asyncio
class TestHygraphContentAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "data": {"createPicardChunk": {"id": "item1"}}
        }))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "hygraph-content"
        loc = json.loads(ref.location)
        assert loc["item_id"] == "item1"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="hygraph-content",
            location=json.dumps({"token": "tok1", "item_id": "i1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "data": {"picardChunk": {"chunk": enc}}
        }))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="hygraph-content",
            location=json.dumps({"token": "tok1", "item_id": "i1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "data": {"deletePicardChunk": {"id": "i1"}}
        }))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="hygraph-content",
            location=json.dumps({"token": "t1", "item_id": "i1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_chunks(self):
        a = _make()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "data": {"picardChunks": [{"id": "i1", "token": "tok1"}]}
        }))
        a._session = session
        refs = await a.list_chunks("m1")
        assert any(json.loads(r.location)["token"] == "tok1" for r in refs)

    async def test_health_check_no_token(self):
        assert await HygraphContentAdapter(endpoint="", auth_token="").health_check() is False

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}
