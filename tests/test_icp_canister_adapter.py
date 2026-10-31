"""Tests for ICPCanisterAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("ICP_CANISTER_ID"),
    reason="ICP_CANISTER_ID not set (requires local dfx or IC deployment)",
)


@pytest.fixture
def adapter():
    from picard.adapters.icp_canister_adapter import ICPCanisterAdapter
    return ICPCanisterAdapter(
        canister_id=os.getenv("ICP_CANISTER_ID", ""),
        identity_pem=os.getenv("ICP_IDENTITY_PEM", ""),
        network=os.getenv("ICP_NETWORK", "local"),
        replica_url=os.getenv("ICP_REPLICA_URL", "http://127.0.0.1:4943"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "icp-canister"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_icp:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("icp-canister://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
