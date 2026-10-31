"""Tests for the Bluesky list adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.bluesky_list_adapter import BlueskyListAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"bsky",
    ).encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make_adapter(**kwargs) -> BlueskyListAdapter:
    defaults = dict(handle="user.bsky.social", app_password="apppassword")
    defaults.update(kwargs)
    a = BlueskyListAdapter(**defaults)
    a._jwt = "fake-jwt"
    a._did = "did:plc:abc123"
    return a


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "bluesky-list"
        assert p.persistent is True


@pytest.mark.asyncio
class TestBlueskyListAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "uri": "at://did:plc:abc/app.bsky.graph.list/rkey123", "cid": "cid1",
        }))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "bluesky-list"
        loc = json.loads(ref.location)
        assert "list_uri" in loc
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="bluesky-list",
            location=json.dumps({"token": "tok1", "list_uri": "at://did/list/rkey",
                                  "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_fetches_record(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={"value": {"description": enc}}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="bluesky-list",
            location=json.dumps({"token": "tok1",
                                  "list_uri": "at://did/list/rkey123",
                                  "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["t1"] = "enc"
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(status=200))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="bluesky-list",
            location=json.dumps({"token": "t1", "list_uri": "at://did/list/rkey123",
                                  "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_credentials(self):
        a = BlueskyListAdapter(handle="", app_password="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
