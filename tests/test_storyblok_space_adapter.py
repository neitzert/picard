"""Tests for the Storyblok space adapter -- mocked, no network calls."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from picard.adapters.base import StoredChunkRef
from picard.adapters.storyblok_space_adapter import StoryblokSpaceAdapter
from picard.chunker import Chunk


def _enc(manifest_id: str = "m1") -> str:
    return Chunk(version=1, manifest_id=manifest_id, block_index=0,
                 chunk_index=0, total_chunks=1, payload=b"sb").encode()


def _cm(status: int = 200, json_data=None):
    resp = AsyncMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data or {})
    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make(**kw) -> StoryblokSpaceAdapter:
    defaults = dict(api_token="sb-token", space_id="sp1")
    defaults.update(kw)
    return StoryblokSpaceAdapter(**defaults)


class TestProfile:
    def test_name(self):
        assert _make().profile().name == "storyblok-space"


@pytest.mark.asyncio
class TestStoryblokSpaceAdapter:
    async def test_write_chunk(self):
        a = _make()
        enc = _enc()
        session = AsyncMock()
        session.post = MagicMock(return_value=_cm(json_data={"story": {"id": 42}}))
        a._session = session
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "storyblok-space"
        loc = json.loads(ref.location)
        assert loc["story_id"] == "42"

    async def test_read_from_cache(self):
        a = _make()
        enc = _enc()
        a._reg["tok1"] = enc
        ref = StoredChunkRef(
            adapter_name="storyblok-space",
            location=json.dumps({"token": "tok1", "story_id": "42", "manifest": "m1"}),
        )
        assert await a.read_chunk(ref) == enc

    async def test_delete_chunk(self):
        a = _make()
        a._reg["t1"] = "x"
        session = AsyncMock()
        session.delete = MagicMock(return_value=_cm(status=204))
        a._session = session
        ref = StoredChunkRef(
            adapter_name="storyblok-space",
            location=json.dumps({"token": "t1", "story_id": "42", "manifest": "m1"}),
        )
        assert await a.delete_chunk(ref) is True
        assert "t1" not in a._reg

    async def test_health_check_no_creds(self):
        assert await StoryblokSpaceAdapter(api_token="", space_id="").health_check() is False

    async def test_close(self):
        a = _make()
        a._reg["k"] = "v"
        sess = AsyncMock()
        a._session = sess
        await a.close()
        assert a._reg == {}
