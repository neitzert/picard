"""Tests for IPFSDagCborAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("IPFS_API_URL") and not os.path.exists("/proc/net/unix"),
    reason="IPFS_API_URL not set and local Kubo not detected",
)


@pytest.fixture
def adapter():
    from picard.adapters.ipfs_dag_cbor_adapter import IPFSDagCborAdapter
    return IPFSDagCborAdapter(
        ipfs_api=os.getenv("IPFS_API_URL", "http://localhost:5001"),
        pin=True,
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "ipfs-dag-cbor"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_ipfs_dag:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("ipfs-dag-cbor://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
