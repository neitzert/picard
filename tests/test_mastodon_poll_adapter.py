"""Tests for the Mastodon poll adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.mastodon_poll_adapter import (
    MastodonPollAdapter,
    _chunk_to_options,
    _options_to_chunk,
    _OPT_MAX,
    _MAX_OPTS,
)
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"poll-test",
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


def _make_adapter(**kwargs) -> MastodonPollAdapter:
    defaults = dict(instance_url="https://mastodon.social", access_token="tok123")
    defaults.update(kwargs)
    return MastodonPollAdapter(**defaults)


class TestChunkEncoding:
    def test_short_chunk_two_options(self):
        text = "hello"
        opts = _chunk_to_options(text)
        assert len(opts) >= 2
        assert _options_to_chunk(opts).startswith("hello")

    def test_long_chunk_splits(self):
        text = "x" * (_OPT_MAX + 5)
        opts = _chunk_to_options(text)
        assert len(opts) == 2

    def test_max_options(self):
        text = "x" * (_OPT_MAX * _MAX_OPTS + 10)
        opts = _chunk_to_options(text)
        assert len(opts) == _MAX_OPTS

    def test_roundtrip(self):
        text = "PCHK:2:m1:0:0:3:abc123"
        opts = _chunk_to_options(text)
        recovered = _options_to_chunk(opts)
        assert recovered == text


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "mastodon-poll"
        assert p.persistent is True
        assert p.max_chunk_bytes == _OPT_MAX * _MAX_OPTS


@pytest.mark.asyncio
class TestMastodonPollAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"id": "status1"}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "mastodon-poll"
        loc = json.loads(ref.location)
        assert loc["status_id"] == "status1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="mastodon-poll",
            location=json.dumps({"token": "tok1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_from_poll_options(self):
        a = _make_adapter()
        enc = "PCHK:2:m1:0:0:1:short"
        opts = _chunk_to_options(enc)
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={
            "poll": {"options": [{"title": o} for o in opts]}
        }))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="mastodon-poll",
            location=json.dumps({"token": "tok1", "status_id": "s1", "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["t1"] = "enc"
        session = AsyncMock()
        session.delete = MagicMock(return_value=_cm(status=200))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="mastodon-poll",
            location=json.dumps({"token": "t1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True

    async def test_health_check_no_credentials(self):
        a = MastodonPollAdapter(instance_url="", access_token="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
