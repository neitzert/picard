"""Tests for the Etherscan transaction memo adapter (in-process)."""

from __future__ import annotations

import os
import pytest
from picard.adapters.base import StoredChunkRef
from picard.adapters.etherscan_tx_memo_adapter import EtherscanTxMemoAdapter

LIVE = pytest.mark.skipif(not os.getenv("ETHERSCAN_LIVE"), reason="ETHERSCAN_LIVE not set")


def _enc(mid="m1"):
    from picard.chunker import Chunk
    return Chunk(version=1, manifest_id=mid, block_index=0, chunk_index=0, total_chunks=1, payload=b"test").encode()


@pytest.mark.asyncio
class TestEtherscanTxMemoAdapter:
    async def test_profile(self):
        assert EtherscanTxMemoAdapter().profile().name == "etherscan-tx-memo"

    async def test_write_read(self):
        a = EtherscanTxMemoAdapter()
        enc = _enc()
        ref = await a.write_chunk(enc)
        assert ref.adapter_name == "etherscan-tx-memo"
        assert await a.read_chunk(ref) == enc

    async def test_tx_hash_format(self):
        a = EtherscanTxMemoAdapter()
        import json
        ref = await a.write_chunk(_enc())
        tx_hash = json.loads(ref.location)["tx_hash"]
        assert tx_hash.startswith("0x")
        assert len(tx_hash) == 66

    async def test_read_miss(self):
        with pytest.raises(KeyError):
            await EtherscanTxMemoAdapter().read_chunk(StoredChunkRef(adapter_name="etherscan-tx-memo", location='{"tx_hash":"0xdeadbeef"}'))

    async def test_delete(self):
        a = EtherscanTxMemoAdapter()
        ref = await a.write_chunk(_enc())
        assert await a.delete_chunk(ref) is True
        assert await a.delete_chunk(ref) is False

    async def test_list(self):
        a = EtherscanTxMemoAdapter()
        await a.write_chunk(_enc("tgt"))
        assert len(await a.list_chunks("tgt")) == 1

    async def test_health(self):
        assert await EtherscanTxMemoAdapter().health_check() is True

    @LIVE
    async def test_live_roundtrip(self):
        a = EtherscanTxMemoAdapter()
        enc = _enc("live")
        ref = await a.write_chunk(enc)
        assert await a.read_chunk(ref) == enc
