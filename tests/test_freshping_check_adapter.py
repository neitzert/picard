"""Tests for the Freshping check adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.freshping_check_adapter import FreshpingCheckAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"freshping",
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


def _make_adapter(**kwargs) -> FreshpingCheckAdapter:
    defaults = dict(api_key="fp-api-key")
    defaults.update(kwargs)
    return FreshpingCheckAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "freshping-check"
        assert p.persistent is True
        assert p.max_chunk_bytes <= 300


@pytest.mark.asyncio
class TestFreshpingCheckAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"id": 9876}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "freshping-check"
        loc = json.loads(ref.location)
        assert loc["check_id"] == "9876"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="freshping-check",
            location=json.dumps({"token": "tok1", "check_id": "1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_parses_name(self):
        a = _make_adapter()
        enc = "PCHK:2:m1:0:0:1:abc"
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={"name": f"pcrd:m1:tok1:{enc}"}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="freshping-check",
            location=json.dumps({"token": "tok1", "check_id": "1", "manifest": "m1"}),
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
            adapter_name="freshping-check",
            location=json.dumps({"token": "t1", "check_id": "1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_api_key(self):
        a = FreshpingCheckAdapter(api_key="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
