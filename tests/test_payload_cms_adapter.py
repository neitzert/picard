"""Tests for the Payload CMS adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.payload_cms_adapter import PayloadCmsAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"pl").encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make(**kw) -> PayloadCmsAdapter:
    defaults = dict(api_url="http://localhost:3000", api_key="key123")
    defaults.update(kw)
    return PayloadCmsAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "payload-cms"


@pytest.mark.asyncio
class TestPayloadCmsAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"doc": {"id": "doc1"}}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "payload-cms"
        loc = json.loads(ref.location)
        assert loc["item_id"] == "doc1"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="payload-cms",
            location=json.dumps({"token": "tok1", "item_id": "d1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={"chunk": enc}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="payload-cms",
            location=json.dumps({"token": "tok1", "item_id": "d1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        session = AsyncMock()
        session.delete = MagicMock(return_value=_cm(status=200))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="payload-cms",
            location=json.dumps({"token": "t1", "item_id": "d1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_chunks(self):
        a = _make()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={
            "docs": [{"id": "d1", "token": "tok1", "manifestId": "m1"}],
            "hasNextPage": False,
        }))
        a._session = session
        refs = await a.list_chunks("m1")
        assert any(json.loads(r.location)["token"] == "tok1" for r in refs)

    async def test_health_check_no_url(self):
        assert await PayloadCmsAdapter(api_url="").health_check() is False

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}
