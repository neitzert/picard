"""Tests for the UptimeRobot adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.uptime_robot_adapter import UptimeRobotAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"uptime",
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


def _make_adapter(**kwargs) -> UptimeRobotAdapter:
    defaults = dict(api_key="ur-api-key")
    defaults.update(kwargs)
    return UptimeRobotAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "uptime-robot"
        assert p.persistent is True
        assert p.max_chunk_bytes <= 200


@pytest.mark.asyncio
class TestUptimeRobotAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"monitor": {"id": 7654321}}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "uptime-robot"
        loc = json.loads(ref.location)
        assert loc["monitor_id"] == "7654321"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="uptime-robot",
            location=json.dumps({"token": "tok1", "monitor_id": "1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_fetches_monitor(self):
        a = _make_adapter()
        enc = _sample_encoded()
        manifest_id = "m1"
        tok = "tok1"
        name = f"pcrd:{manifest_id[:8]}:{tok}:{enc}"
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={
            "monitors": [{"id": 1, "friendly_name": name}]
        }))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="uptime-robot",
            location=json.dumps({"token": tok, "monitor_id": "1", "manifest": manifest_id}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["t1"] = "enc"
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"stat": "ok"}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="uptime-robot",
            location=json.dumps({"token": "t1", "monitor_id": "1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_api_key(self):
        a = UptimeRobotAdapter(api_key="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
