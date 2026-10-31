"""Tests for the Honeycomb event adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.honeycomb_event_adapter import HoneycombEventAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"hc").encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make(**kw) -> HoneycombEventAdapter:
    defaults = dict(api_key="hcaik-key", dataset="picard-test")
    defaults.update(kw)
    return HoneycombEventAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "honeycomb-event"


@pytest.mark.asyncio
class TestHoneycombEventAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(status=202, json_data={}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "honeycomb-event"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="honeycomb-event",
            location=json.dumps({"token": "tok1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        ref = StoredChunkRef(
            adapter_name="honeycomb-event",
            location=json.dumps({"token": "t1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_chunks_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        refs = await a.list_chunks("m1")
        assert any(json.loads(r.location)["token"] == "tok1" for r in refs)

    async def test_health_check_no_key(self):
        assert await HoneycombEventAdapter(api_key="").health_check() is False

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}
