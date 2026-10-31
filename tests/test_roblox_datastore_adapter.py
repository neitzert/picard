"""Tests for the Roblox DataStore adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.roblox_datastore_adapter import RobloxDatastoreAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"roblox",
    ).encode()


def _cm(status: int = 200, json_data=None, text_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    resp.text = AsyncMock(return_value=text_data or "")
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make_adapter(**kwargs) -> RobloxDatastoreAdapter:
    defaults = dict(api_key="rblx-api-key", universe_id="12345678",
                    datastore_name="PicardStorage")
    defaults.update(kwargs)
    return RobloxDatastoreAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "roblox-datastore"
        assert p.persistent is True
        assert p.max_chunk_bytes >= 100000


@pytest.mark.asyncio
class TestRobloxDatastoreAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm())
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "roblox-datastore"
        loc = json.loads(ref.location)
        assert loc["manifest"] == "m1"
        assert loc["entry_key"].startswith("picard:m1:")

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        tok = "tok1"
        a._reg[tok] = enc
        ref = StoredChunkRef(
            adapter_name="roblox-datastore",
            location=json.dumps({"token": tok, "entry_key": "picard:m1:tok1",
                                  "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_fetches_entry(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(text_data=json.dumps(enc)))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="roblox-datastore",
            location=json.dumps({"token": "tok1", "entry_key": "picard:m1:tok1",
                                  "manifest": "m1"}),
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
            adapter_name="roblox-datastore",
            location=json.dumps({"token": "t1", "entry_key": "picard:m1:t1",
                                  "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_credentials(self):
        a = RobloxDatastoreAdapter(api_key="", universe_id="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
