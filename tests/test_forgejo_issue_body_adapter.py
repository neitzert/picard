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
        enc = _enc()
        post_resp = AsyncMock()
        post_resp.__aenter__ = AsyncMock(return_value=post_resp)
        post_resp.__aexit__ = AsyncMock(return_value=False)
        post_resp.status = 201
        post_resp.json = AsyncMock(return_value={"number": 42})
        get_resp = AsyncMock()
        get_resp.__aenter__ = AsyncMock(return_value=get_resp)
        get_resp.__aexit__ = AsyncMock(return_value=False)
        get_resp.status = 200
        get_resp.raise_for_status = MagicMock()
        get_resp.json = AsyncMock(return_value={"body": enc})
        session = AsyncMock()
        session.post = MagicMock(return_value=post_resp)
        session.get = MagicMock(return_value=get_resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        result = await a.read_chunk(ref)
        assert result == enc

    async def test_read_from_api(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t", owner="me", repo="myrepo")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.raise_for_status = MagicMock()
        resp.json = AsyncMock(return_value={"body": "api-body"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(
            adapter_name="forgejo-issue-body", location='{"issue_number": 42}'))
        assert result == "api-body"

    async def test_list(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t", owner="me", repo="myrepo")
        enc = _enc("tgt")
        page1_resp = AsyncMock()
        page1_resp.__aenter__ = AsyncMock(return_value=page1_resp)
        page1_resp.__aexit__ = AsyncMock(return_value=False)
        page1_resp.status = 200
        page1_resp.json = AsyncMock(return_value=[{"number": 1, "body": enc}])
        page2_resp = AsyncMock()
        page2_resp.__aenter__ = AsyncMock(return_value=page2_resp)
        page2_resp.__aexit__ = AsyncMock(return_value=False)
        page2_resp.status = 200
        page2_resp.json = AsyncMock(return_value=[])
        session = AsyncMock()
        session.get = MagicMock(side_effect=[page1_resp, page2_resp])
        a._get_session = AsyncMock(return_value=session)
        refs = await a.list_chunks("tgt")
        assert len(refs) == 1

    async def test_health(self):
        a = ForgejoIssueBodyAdapter(base_url="https://forgejo.example.com", token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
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
