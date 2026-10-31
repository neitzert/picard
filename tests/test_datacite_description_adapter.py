"""Tests for the DataCite description adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.datacite_description_adapter import DataciteDescriptionAdapter

LIVE = pytest.mark.skipif(not os.getenv("DATACITE_REPOSITORY_ID"), reason="DATACITE_REPOSITORY_ID not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestDataciteDescriptionAdapter:
    async def test_profile(self):
        assert DataciteDescriptionAdapter().profile().name == "datacite-description"

    async def test_write_caches(self):
        a = DataciteDescriptionAdapter(repository_id="repo", password="pass")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 201
        session = AsyncMock()
        session.post = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        a = DataciteDescriptionAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"data": {"attributes": {"descriptions": []}}})
        resp.raise_for_status = AsyncMock()
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        with pytest.raises(KeyError):
            await a.read_chunk(StoredChunkRef(adapter_name="datacite-description", location='{"doi":"10.test/x"}'))

    async def test_delete(self):
        a = DataciteDescriptionAdapter()
        a._cache['{"doi":"10.test/x"}'] = "data"
        assert await a.delete_chunk(StoredChunkRef(adapter_name="datacite-description", location='{"doi":"10.test/x"}')) is True

    async def test_list(self):
        a = DataciteDescriptionAdapter()
        a._cache['{"doi":"10.test/1"}'] = _enc("tgt")
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = DataciteDescriptionAdapter()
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
        a = DataciteDescriptionAdapter(
            repository_id=os.environ["DATACITE_REPOSITORY_ID"],
            password=os.environ.get("DATACITE_PASSWORD", ""),
        )
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
