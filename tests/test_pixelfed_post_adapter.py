"""Tests for the PixelFed post adapter -- mocked, no network calls."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.pixelfed_post_adapter import PixelfedPostAdapter
from picard.chunker import Chunk


def _sample_encoded(manifest_id: str = "m1") -> str:
    return Chunk(
        version=1, manifest_id=manifest_id, block_index=0,
        chunk_index=0, total_chunks=1, payload=b"pixelfed",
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


def _make_adapter(**kwargs) -> PixelfedPostAdapter:
    defaults = dict(instance_url="https://pixelfed.social", access_token="tok123")
    defaults.update(kwargs)
    return PixelfedPostAdapter(**defaults)


class TestProfile:
    def test_name(self):
        p = _make_adapter().profile()
        assert p.name == "pixelfed-post"
        assert p.persistent is True


@pytest.mark.asyncio
class TestPixelfedPostAdapter:
    async def test_write_chunk(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.post = MagicMock(side_effect=[
            _cm(json_data={"id": "media1"}),
            _cm(json_data={"id": "status1"}),
        ])
        session.close = AsyncMock()
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "pixelfed-post"
        loc = json.loads(ref.location)
        assert loc["status_id"] == "status1"

    async def test_read_from_cache(self):
        a = _make_adapter()
        enc = _sample_encoded()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="pixelfed-post",
            location=json.dumps({"token": "tok1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_read_strips_html(self):
        a = _make_adapter()
        enc = _sample_encoded()
        session = AsyncMock()
        session.get = MagicMock(return_value=_cm(json_data={"content": f"<p>{enc}</p>"}))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="pixelfed-post",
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
            adapter_name="pixelfed-post",
            location=json.dumps({"token": "t1", "status_id": "s1", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_credentials(self):
        a = PixelfedPostAdapter(instance_url="", access_token="")
        assert await a.health_check() is False

    async def test_close(self):
        a = _make_adapter()
        a._reg["k"] = "v"
        mock_sess = AsyncMock()
        a._session = mock_sess
        await a.close()
        assert a._reg == {}
