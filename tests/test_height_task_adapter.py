"""Tests for height-task adapter."""

from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picard.adapters.height_task_adapter import HeightTaskAdapter
from picard.adapters.base import StoredChunkRef

LIVE = pytest.mark.skipif(
    not os.getenv("HEIGHT_API_KEY"),
    reason="HEIGHT_API_KEY not set",
)


def _ctx(*, status=200, jdata=None, text=None):
    resp = AsyncMock()
    resp.__aenter__ = AsyncMock(return_value=resp)
    resp.__aexit__ = AsyncMock(return_value=False)
    resp.status = status
    resp.raise_for_status = MagicMock()
    if jdata is not None:
        resp.json = AsyncMock(return_value=jdata)
    if text is not None:
        resp.text = AsyncMock(return_value=text)
    return resp


def _sess(*, post=None, get=None, delete=None):
    session = MagicMock()
    session.closed = False
    if post is not None:
        session.post = MagicMock(return_value=post)
    if get is not None:
        session.get = MagicMock(return_value=get)
    if delete is not None:
        session.delete = MagicMock(return_value=delete)
    return session


@pytest.mark.asyncio
class TestHeightTaskAdapter:
    async def test_profile(self):
        a = HeightTaskAdapter()
        p = a.profile()
        assert p.name == "height-task"
        assert p.max_chunk_bytes > 0

    async def test_write_read(self):
        chunk = "PCHK:2:manifest1:0:0:1:dGVzdA=="
        task_id = "task_abc123"
        write_resp = _ctx(status=200, jdata={"task": {"id": task_id}})
        read_resp = _ctx(status=200, jdata={"task": {"description": chunk}})
        session = _sess(post=write_resp, get=read_resp)
        a = HeightTaskAdapter()
        a._session = session
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "height-task"
        assert task_id in ref.location
        result = await a.read_chunk(ref)
        assert result == chunk

    async def test_delete_chunk(self):
        chunk = "PCHK:2:manifest2:0:0:1:dGVzdA=="
        task_id = "task_del456"
        write_resp = _ctx(status=200, jdata={"task": {"id": task_id}})
        del_resp = _ctx(status=200)
        session = _sess(post=write_resp, delete=del_resp)
        a = HeightTaskAdapter()
        a._session = session
        ref = await a.write_chunk(chunk)
        assert await a.delete_chunk(ref) is True

    async def test_list_chunks(self):
        a = HeightTaskAdapter()
        refs = await a.list_chunks("mymanifest")
        assert isinstance(refs, list)

    async def test_health_check(self):
        health_resp = _ctx(status=200)
        session = _sess(get=health_resp)
        a = HeightTaskAdapter()
        a._session = session
        assert await a.health_check() is True

    async def test_health_check_fail(self):
        health_resp = _ctx(status=401)
        session = _sess(get=health_resp)
        a = HeightTaskAdapter()
        a._session = session
        assert await a.health_check() is False

    async def test_read_missing(self):
        resp = _ctx(status=404)
        resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        session = _sess(get=resp)
        a = HeightTaskAdapter()
        a._session = session
        ref = StoredChunkRef(adapter_name="height-task", location='{"task_id": "nonexistent"}')
        with pytest.raises(Exception):
            await a.read_chunk(ref)

    @LIVE
    async def test_live_roundtrip(self):
        a = HeightTaskAdapter()
        chunk = "PCHK:2:live_test:0:0:1:dGVzdA=="
        ref = await a.write_chunk(chunk)
        assert ref.adapter_name == "height-task"
        result = await a.read_chunk(ref)
        assert result == chunk
