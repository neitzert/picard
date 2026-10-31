"""Tests for AvalancheMemoAdapter."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("AVALANCHE_PRIVATE_KEY"),
    reason="AVALANCHE_PRIVATE_KEY not set",
)


@pytest.fixture
def adapter():
    from picard.adapters.avalanche_memo_adapter import AvalancheMemoAdapter
    return AvalancheMemoAdapter(
        private_key=os.getenv("AVALANCHE_PRIVATE_KEY", ""),
        rpc_url=os.getenv("AVALANCHE_RPC_URL", "https://api.avax-test.network/ext/bc/C/rpc"),
        chain_id=int(os.getenv("AVALANCHE_CHAIN_ID", "43113")),
    )


@pytest.mark.asyncio
async def test_profile(adapter):
    p = adapter.profile()
    assert p.name == "avalanche-memo"
    assert p.persistent is True


@pytest.mark.asyncio
async def test_health_check(adapter):
    assert await adapter.health_check()


@pytest.mark.asyncio
async def test_write_read_delete(adapter):
    chunk = "PCHK:2:manifest_avax:1:1:1:dGVzdA"
    ref = await adapter.write_chunk(chunk)
    assert ref.location.startswith("avalanche-memo://")
    result = await adapter.read_chunk(ref)
    assert result == chunk
    assert await adapter.delete_chunk(ref)
