"""Tests for the ORCID biography adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.orcid_biography_adapter import OrcidBiographyAdapter

LIVE = pytest.mark.skipif(not os.getenv("ORCID_ACCESS_TOKEN"), reason="ORCID_ACCESS_TOKEN not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestOrcidBiographyAdapter:
    async def test_profile(self):
        assert OrcidBiographyAdapter().profile().name == "orcid-biography"

    async def test_write_caches(self):
        a = OrcidBiographyAdapter(orcid_id="0000-0000-0000-0000", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        session = AsyncMock()
        session.put = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_from_api(self):
        a = OrcidBiographyAdapter(orcid_id="0000-0001-0000-0001", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"content": "test-content"})
        resp.raise_for_status = MagicMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        result = await a.read_chunk(StoredChunkRef(adapter_name="orcid-biography", location='{"chunk_id":"x","orcid_id":"0000-0001-0000-0001"}'))
        assert result == "test-content"

    async def test_delete(self):
        a = OrcidBiographyAdapter()
        a._cache['{"chunk_id":"x"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="orcid-biography", location='{"chunk_id":"x"}')) is True

    async def test_list(self):
        a = OrcidBiographyAdapter()
        a._cache['{"chunk_id":"1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = OrcidBiographyAdapter(orcid_id="0000-0000-0000-0000", access_token="t")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 401
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = OrcidBiographyAdapter(
            orcid_id=os.environ.get("ORCID_ID", ""),
            access_token=os.environ["ORCID_ACCESS_TOKEN"],
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
