"""Tests for the Lemmy post adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.lemmy_post_adapter import LemmyPostAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"lemmy-data",
    ).encode()


def _mock_session(method: str, status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    session = AsyncMock()
    setattr(session, method, MagicMock(return_value=cm))
    session.close = AsyncMock()
    return session


def _make_adapter(**kwargs) -> LemmyPostAdapter:
    defaults = dict(instance_url="https://lemmy.world",
                    username="testuser", password="testpass",
                    community_name="picard_storage")
    defaults.update(kwargs)
    a = LemmyPostAdapter(**defaults)
    a._jwt = "fake-jwt"
    a._community_id = 42
    return a


class TestProfile:
    def test_name(self):
        a = _make_adapter()
        p = a.profile()
        assert p.name == "lemmy-post"
        assert p.persistent is True
        assert p.rate_limit_per_min <= 30


@pytest.mark.asyncio
class TestLemmyPostAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("post", json_data={
            "post_view": {"post": {"id": 99}}
        })
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "lemmy-post"
        loc = json.loads(ref.location)
        assert loc["post_id"] == 99
        assert loc["manifest"] == "m1"

    async def test_read_chunk_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        tok = "tok1"
        a._reg[tok] = enc
        ref = StoredChunkRef(
            adapter_name="lemmy-post",
            location=json.dumps({"token": tok, "post_id": 10, "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_fetches_post(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("get", json_data={
            "post_view": {"post": {"id": 10, "name": "t", "body": enc}}
        })
        ref = StoredChunkRef(
            adapter_name="lemmy-post",
            location=json.dumps({"token": "tok1", "post_id": 10, "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        tok = "tok1"
        a._reg[tok] = "enc"
        a._session = _mock_session("post", status=200)
        ref = StoredChunkRef(
            adapter_name="lemmy-post",
            location=json.dumps({"token": tok, "post_id": 10, "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert tok not in a._reg

    async def test_list_chunks_empty(self):
        a = _make_adapter()
        a._session = _mock_session("get", json_data={"posts": []})
        refs = await a.list_chunks("m1")
        assert refs == []

    async def test_list_chunks_finds_matching(self):
        a = _make_adapter()
        enc = _sample_encoded("m1")
        tok = "abc123"
        resp1 = AsyncMock()
        resp1.status = 200
        resp1.json = AsyncMock(return_value={"posts": [
            {"post": {"id": 5, "name": f"picard:m1:{tok}", "body": enc}},
            {"post": {"id": 6, "name": "picard:m2:xxx", "body": "other"}},
        ]})
        cm1 = AsyncMock()
        cm1.__aenter__ = AsyncMock(return_value=resp1)
        cm1.__aexit__ = AsyncMock(return_value=False)
        resp2 = AsyncMock()
        resp2.status = 200
        resp2.json = AsyncMock(return_value={"posts": []})
        cm2 = AsyncMock()
        cm2.__aenter__ = AsyncMock(return_value=resp2)
        cm2.__aexit__ = AsyncMock(return_value=False)
        session = AsyncMock()
        session.get = MagicMock(side_effect=[cm1, cm2])
        a._session = session

        refs = await a.list_chunks("m1")
        assert len(refs) == 1
        assert json.loads(refs[0].location)["token"] == tok

    async def test_health_check_no_url(self):
        a = LemmyPostAdapter(instance_url="", username="u", password="p")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
