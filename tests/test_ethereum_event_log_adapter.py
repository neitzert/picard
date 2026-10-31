"""Tests for EthereumEventLogAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("ETHEREUM_RPC_URL") or not os.getenv("ETHEREUM_PRIVATE_KEY") or not os.getenv("PICARD_STORE_CONTRACT"),
    reason="ETHEREUM_RPC_URL, ETHEREUM_PRIVATE_KEY, PICARD_STORE_CONTRACT not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.ethereum_event_log_adapter import EthereumEventLogAdapter
    return EthereumEventLogAdapter(
        rpc_url=os.getenv("ETHEREUM_RPC_URL", "https://rpc.sepolia.org"),
        private_key=os.getenv("ETHEREUM_PRIVATE_KEY", ""),
        contract_address=os.getenv("PICARD_STORE_CONTRACT", ""),
        chain_id=int(os.getenv("ETHEREUM_CHAIN_ID", "11155111")),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "ethereum-event-log"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_eth_el:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("ethereum-event-log://")
    assert await adapter.delete_chunk(ref)
