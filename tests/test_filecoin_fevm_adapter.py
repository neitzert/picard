"""Tests for FilecoinFEVMAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("FILECOIN_PRIVATE_KEY"),
    reason="FILECOIN_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.filecoin_fevm_adapter import FilecoinFEVMAdapter
    return FilecoinFEVMAdapter(
        private_key=os.getenv("FILECOIN_PRIVATE_KEY", ""),
        rpc_url=os.getenv("FILECOIN_RPC_URL", "https://api.calibration.node.glif.io/rpc/v1"),
        chain_id=int(os.getenv("FILECOIN_CHAIN_ID", "314159")),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "filecoin-fevm"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_fil:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("filecoin-fevm://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
