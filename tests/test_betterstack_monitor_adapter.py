"""Tests for the Better Stack monitor adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.betterstack_monitor_adapter import BetterStackMonitorAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"bs",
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


def _make_adapter(**kwargs) -> BetterStackMonitorAdapter:
    defaults = dict(api_token="bs-api-token")
    defaults.update(kwargs)
    return BetterStackMonitorAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "betterstack-monitor"
        assert p.persistent is True


@pytest.mark.asyncio
class TestBetterStackMonitorAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "data": {"id": "mon123", "attributes": {}}
        }))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "betterstack-monitor"
        loc = json.loads(ref.location)
        assert loc["monitor_id"] == "mon123"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="betterstack-monitor",
            location=json.dumps({"token": "tok1", "monitor_id": "m1id", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_parses_pronounceable_name(self):
        a = _make_adapter()
        enc = _sample_encoded()
        manifest_id = "m1"
        tok = "tok1"
        name = f"pcrd-{manifest_id[:8]}-{tok}-{enc}"
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={
            "data": {"id": "mid", "attributes": {"pronounceable_name": name}}
        }))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="betterstack-monitor",
            location=json.dumps({"token": tok, "monitor_id": "mid", "manifest": manifest_id}),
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
            adapter_name="betterstack-monitor",
            location=json.dumps({"token": "t1", "monitor_id": "mid", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_token(self):
        a = BetterStackMonitorAdapter(api_token="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
