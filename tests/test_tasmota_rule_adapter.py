"""Tests for the Tasmota rule adapter."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.tasmota_rule_adapter import TasmotaRuleAdapter

LIVE = pytest.mark.skipif(not os.getenv("TASMOTA_HOST"), reason="TASMOTA_HOST not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestTasmotaRuleAdapter:
    async def test_profile(self):
        assert TasmotaRuleAdapter().profile().name == "tasmota-rule"

    async def test_write_read(self):
        a = TasmotaRuleAdapter()
        enc = _enc()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"Rule1": "stored"})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc

    async def test_read_miss(self):
        from unittest.mock import MagicMock
        a = TasmotaRuleAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 404
        resp.raise_for_status = MagicMock(side_effect=Exception("404 Not Found"))
        sess = AsyncMock()
        sess.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=sess)
        with pytest.raises(Exception):
            await a.read_chunk(StoredChunkRef(adapter_name="tasmota-rule", location='{"rule_slot":"Rule9"}'))

    async def test_delete(self):
        from unittest.mock import MagicMock
        a = TasmotaRuleAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        sess = AsyncMock()
        sess.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=sess)
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True

    async def test_list(self):
        from unittest.mock import MagicMock
        a = TasmotaRuleAdapter()
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        sess = AsyncMock()
        sess.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=sess)
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        a = TasmotaRuleAdapter(host="tasmota.local")
        resp = AsyncMock()
        resp.__aenter__ = AsyncMock(return_value=resp)
        resp.__aexit__ = AsyncMock(return_value=False)
        resp.status = 200
        resp.json = AsyncMock(return_value={"Status": {"Module": 1}})
        session = AsyncMock()
        session.get = MagicMock(return_value=resp)
        a._get_session = AsyncMock(return_value=session)
        assert await a.health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = TasmotaRuleAdapter(host=os.environ["TASMOTA_HOST"])
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
        await a.close()
