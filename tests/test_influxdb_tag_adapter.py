"""Tests for the InfluxDB tag adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.influxdb_tag_adapter import InfluxdbTagAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"idb").encode()


def _cm(status: int = 204, json_data=None, text_data: str = ""):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    resp.text = AsyncMock(return_value=text_data)
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make(**kw) -> InfluxdbTagAdapter:
    defaults = dict(url="http://localhost:8086", token="influx-token", org="myorg", bucket="picard")
    defaults.update(kw)
    return InfluxdbTagAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "influxdb-tag"


@pytest.mark.asyncio
class TestInfluxdbTagAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(status=204))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "influxdb-tag"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="influxdb-tag",
            location=json.dumps({"token": "tok1", "ts_ns": 0, "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(status=204))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="influxdb-tag",
            location=json.dumps({"token": "t1", "ts_ns": 0, "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_creds(self):
        assert await InfluxdbTagAdapter(url="", token="").health_check() is False

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}


class TestInfluxdbTagEscape:
    def test_escape_tag(self):
        a = _make()
        assert a._escape_tag("a,b c=d") == r"a\,b\ c\=d"

    def test_escape_field(self):
        a = _make()
        assert a._escape_field('a"b') == r'a\"b'
