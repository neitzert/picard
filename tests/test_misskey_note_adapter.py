"""Tests for the Misskey note adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.misskey_note_adapter import MisskeyNoteAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"misskey",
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


def _make_adapter(**kwargs) -> MisskeyNoteAdapter:
    defaults = dict(instance_url="https://misskey.io", api_key="testkey")
    defaults.update(kwargs)
    return MisskeyNoteAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "misskey-note"
        assert p.persistent is True


@pytest.mark.asyncio
class TestMisskeyNoteAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("post", json_data={"createdNote": {"id": "note123"}})
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "misskey-note"
        loc = json.loads(ref.location)
        assert loc["note_id"] == "note123"
        assert loc["manifest"] == "m1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="misskey-note",
            location=json.dumps({"token": "tok1", "note_id": "n1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_parses_text(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._session = _mock_session("post", json_data={"text": f"picard:m1:tok1\n{enc}"})
        ref = StoredChunkRef(
            adapter_name="misskey-note",
            location=json.dumps({"token": "tok1", "note_id": "n1", "manifest": "m1"}),
        )
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_delete_chunk(self):
        a = _make_adapter()
        a._reg["tok1"] = "enc"
        a._session = _mock_session("post", status=204)
        ref = StoredChunkRef(
            adapter_name="misskey-note",
            location=json.dumps({"token": "tok1", "note_id": "n1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "tok1" not in a._reg

    async def test_list_from_cache(self):
        a = _make_adapter()
        a._reg["t1"] = _sample_encoded("m1")
        a._reg["t2"] = _sample_encoded("m2")
        refs = await a.list_chunks("m1")
        assert len(refs) == 1

    async def test_health_check_no_credentials(self):
        a = MisskeyNoteAdapter(instance_url="", api_key="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
