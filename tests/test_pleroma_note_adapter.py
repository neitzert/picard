"""Tests for the Pleroma note adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.pleroma_note_adapter import PleromaNote
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"pleroma-payload",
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


def _make_adapter(**kwargs) -> PleromaNote:
    defaults = dict(instance_url="https://pleroma.social", access_token="token123")
    defaults.update(kwargs)
    return PleromaNote(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "pleroma-note"
        assert p.persistent is True
        assert p.max_chunk_bytes >= 1000


@pytest.mark.asyncio
class TestPleromaNote:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("post", json_data={"id": "777"})
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "pleroma-note"
        loc = json.loads(ref.location)
        assert loc["status_id"] == "777"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="pleroma-note",
            location=json.dumps({"token": "tok1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_strips_html(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("get", json_data={"content": f"<p>{enc}</p>"})
        ref = StoredChunkRef(
            adapter_name="pleroma-note",
            location=json.dumps({"token": "tok1", "status_id": "s1", "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["t1"] = "enc"
        a._session = _mock_session("delete", status=200)
        ref = StoredChunkRef(
            adapter_name="pleroma-note",
            location=json.dumps({"token": "t1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_list_from_cache(self):
        a = _make_adapter()
        a._reg["t1"] = _sample_encoded("m1")
        a._reg["t2"] = _sample_encoded("m2")
        refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_no_credentials(self):
        a = PleromaNote(instance_url="", access_token="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
