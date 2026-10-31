"""Tests for CosmosMemoAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("COSMOS_MNEMONIC"),
    reason="COSMOS_MNEMONIC not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.cosmos_memo_adapter import CosmosMemoAdapter
    return CosmosMemoAdapter(
        mnemonic=os.getenv("COSMOS_MNEMONIC", ""),
        rpc_url=os.getenv("COSMOS_RPC_URL", "https://rpc.sentry-01.theta-testnet.polypore.xyz:443"),
        rest_url=os.getenv("COSMOS_REST_URL", "https://rest.sentry-01.theta-testnet.polypore.xyz"),
        chain_id=os.getenv("COSMOS_CHAIN_ID", "theta-testnet-001"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "cosmos-memo"
    assert p.max_chunk_bytes == 256


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_cosmos:1:1:1:dA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("cosmos-memo://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
