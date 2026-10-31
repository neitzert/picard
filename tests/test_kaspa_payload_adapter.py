"""Tests for KaspaPayloadAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("KASPA_PRIVATE_KEY"),
    reason="KASPA_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.kaspa_payload_adapter import KaspaPayloadAdapter
    return KaspaPayloadAdapter(
        private_key=os.getenv("KASPA_PRIVATE_KEY", ""),
        rpc_url=os.getenv("KASPA_RPC_URL", ""),
        network=os.getenv("KASPA_NETWORK", "testnet-11"),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "kaspa-payload"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_kaspa:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("kaspa-payload://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
