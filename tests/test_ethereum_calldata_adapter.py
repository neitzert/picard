"""Tests for EthereumCalldataAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("ETHEREUM_RPC_URL") or not os.getenv("ETHEREUM_PRIVATE_KEY"),
    reason="ETHEREUM_RPC_URL and ETHEREUM_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.ethereum_calldata_adapter import EthereumCalldataAdapter
    return EthereumCalldataAdapter(
        rpc_url=os.getenv("ETHEREUM_RPC_URL", "https://rpc.sepolia.org"),
        private_key=os.getenv("ETHEREUM_PRIVATE_KEY", ""),
        chain_id=int(os.getenv("ETHEREUM_CHAIN_ID", "11155111")),
    )


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "ethereum-calldata"
    assert p.persistent is True
    assert p.max_chunk_bytes > 0


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_eth_cd:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("ethereum-calldata://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
