"""Tests for the Forgejo issue body adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.forgejo_issue_body_adapter import ForgejoIssueBodyAdapter

LIVE = pytest.mark.skipif(not os.getenv("FORGEJO_TOKEN"), reason="FORGEJO_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestForgejoIssueBodyAdapter:
    async def test_profile(self):
        assert ForgejoIssueBodyAdapter().profile().name == "forgejo-issue-body"

    async def test_write_caches(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t", owner="me", repo="myrepo")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 201
        resp.json = AsyncMock(return_value={"number": 42, "body": "x"})
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t", owner="me", repo="myrepo")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"body": "api-body"})
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="forgejo-issue-body", location='{"number":"42"}'))
        assert result == "api-body"

    async def test_list(self):
        a = ForgejoIssueBodyAdapter()
        a._cache['{"number":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"version": "7.0.0"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = ForgejoIssueBodyAdapter(
            base_url=os.environ.get("FORGEJO_BASE_URL", "https://codeberg.org"),
            token=os.environ["FORGEJO_TOKEN"],
            owner=os.environ.get("FORGEJO_OWNER", ""),
            repo=os.environ.get("FORGEJO_REPO", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
