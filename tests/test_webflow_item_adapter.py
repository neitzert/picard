"""Tests for the Webflow CMS item adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.webflow_item_adapter import WebflowItemAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"wf").encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make_adapter(**kwargs) -> WebflowItemAdapter:
    defaults = dict(api_token="wf-token", site_id="site1", collection_id="coll1")
    defaults.update(kwargs)
    return WebflowItemAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make_adapter().profile().name == "webflow-item"
        assert _make_adapter().profile().persistent is True


@pytest.mark.asyncio
class TestWebflowItemAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"id": "item123"}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "webflow-item"
        loc = json.loads(ref.location)
        assert loc["item_id"] == "item123"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="webflow-item",
            location=json.dumps({"token": "tok1", "item_id": "i1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={"fieldData": {"picard-data": enc}}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="webflow-item",
            location=json.dumps({"token": "tok1", "item_id": "i1", "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["t1"] = "enc"
        session = AsyncMock()
        session.delete = MagicMock(return_value=_cm(status=204))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="webflow-item",
            location=json.dumps({"token": "t1", "item_id": "i1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_chunks(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={
            "items": [{"id": "i1", "fieldData": {"name": "picard:m1:tok1"}}]
        }))
        a._session = session
        refs = await a.list_chunks("m1")
        assert any(json.loads(r.location)["token"] == "tok1" for r in refs)

    async def test_health_check_no_token(self):
        assert await WebflowItemAdapter(api_token="").health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}
